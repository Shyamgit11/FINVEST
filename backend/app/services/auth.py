"""Accounts and sessions. Refresh tokens rotate; replaying an old one ends the whole session."""

import hashlib
import logging
import uuid
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AuthError, ConflictError, ForbiddenError
from app.core.security import hash_password, hash_token, new_refresh_token, verify_password
from app.models import Portfolio, RefreshToken, SavedScreen, Transaction, User, WatchlistItem
from app.models.entities import utcnow
from app.providers import get_provider
from app.services.documents import DocumentService

logger = logging.getLogger("finvest.auth")
# Two tabs can refresh at the same moment; a replay this soon after rotation is not treated as theft.
REUSE_GRACE = timedelta(seconds=20)
GUEST_LIFETIME = timedelta(hours=24)


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def register(self, email: str, password: str, display_name: str) -> User:
        user = User(email=email.lower(), password_hash=hash_password(password), display_name=display_name)
        self.db.add(user)
        try:
            self.db.flush()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("An account with this email already exists.") from exc
        self.db.add(Portfolio(user_id=user.id, name="My portfolio"))
        self.db.commit()
        return user

    def login(self, email: str, password: str) -> User:
        user = self.db.scalar(select(User).where(User.email == email.lower()))
        if not verify_password(password, user.password_hash if user else None):
            raise AuthError("The email or password is not correct.")
        return user

    def issue_refresh_token(self, user_id: str, family_id: str | None = None) -> str:
        token = new_refresh_token()
        self.db.add(
            RefreshToken(
                user_id=user_id,
                family_id=family_id or str(uuid.uuid4()),
                token_hash=hash_token(token),
                expires_at=utcnow() + timedelta(days=get_settings().refresh_token_days),
            )
        )
        self.db.commit()
        return token

    def rotate(self, token: str) -> tuple[User, str]:
        record = self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(token)))
        now = utcnow()
        if not record or record.expires_at < now:
            raise AuthError("Your session has expired. Sign in again.")
        if record.revoked_at:
            live = self.db.scalar(
                select(RefreshToken.id).where(
                    RefreshToken.family_id == record.family_id, RefreshToken.revoked_at.is_(None)
                )
            )
            # A signed-out family has no live token, so the grace period cannot revive it.
            if not live or now - record.revoked_at > REUSE_GRACE:
                self._revoke_family(record.family_id)
                logger.warning("Refresh token reuse for user %s; session revoked", record.user_id)
                raise AuthError("Your session has ended. Sign in again.")
        else:
            record.revoked_at = now
        user = self.db.get(User, record.user_id)
        return user, self.issue_refresh_token(user.id, record.family_id)

    def _revoke_family(self, family_id: str) -> None:
        self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )
        self.db.commit()

    def logout(self, token: str | None) -> None:
        if not token:
            return
        record = self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(token)))
        if record:
            self._revoke_family(record.family_id)

    def change_password(self, user: User, current: str, new: str) -> None:
        if user.is_guest:
            raise ForbiddenError("Guest accounts have no password.")
        if not verify_password(current, user.password_hash):
            raise AuthError("The current password is not correct.", code="wrong_password")
        user.password_hash = hash_password(new)
        self.db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
        self.db.commit()

    def delete_account(self, user: User) -> None:
        self.db.delete(user)
        self.db.commit()

    def create_guest(self) -> User:
        """A private, temporary account filled with sample data. Old guests are removed first."""
        self.db.execute(delete(User).where(User.is_guest, User.created_at < utcnow() - GUEST_LIFETIME))
        name = uuid.uuid4().hex[:12]
        user = User(email=f"guest-{name}@demo.invalid", display_name="Guest analyst", is_guest=True)
        self.db.add(user)
        self.db.flush()
        if get_provider().meta().mode == "demo":
            seed_demo_account(self.db, user)
        else:
            self.db.add(Portfolio(user_id=user.id, name="My portfolio"))
        self.db.commit()
        return user


# (sessions ago, kind, ticker, amount in dollars for buys or share of the position for sales)
CORE_TRADES = (
    (700, "BUY", "HLDN.SIM", 24000), (700, "BUY", "MLLD.SIM", 16000), (698, "BUY", "CRDX.SIM", 18000),
    (640, "BUY", "FNRD.SIM", 15000), (610, "BUY", "STLN.SIM", 12000), (540, "BUY", "BRKH.SIM", 14000),
    (470, "BUY", "PTRG.SIM", 9000), (400, "BUY", "QVRA.SIM", 13000), (330, "SELL", "STLN.SIM", 1.0),
    (300, "BUY", "ELMW.SIM", 11000), (210, "SELL", "HLDN.SIM", 0.3), (205, "BUY", "TRVN.SIM", 10000),
    (120, "BUY", "PXFR.SIM", 9000), (45, "SELL", "PTRG.SIM", 0.5), (12, "BUY", "CRDX.SIM", 6000),
)  # fmt: skip
GROWTH_TRADES = (
    (420, "BUY", "NTHL.SIM", 9000), (420, "BUY", "KRTH.SIM", 7000), (380, "BUY", "VLMR.SIM", 8000),
    (260, "BUY", "PXFR.SIM", 9000), (150, "SELL", "KRTH.SIM", 0.5), (90, "BUY", "SLNV.SIM", 8000),
)  # fmt: skip


def seed_demo_account(db: Session, user: User) -> None:
    provider = get_provider()

    def fill(name: str, description: str, trades: tuple) -> None:
        portfolio = Portfolio(user_id=user.id, name=name, description=description)
        held: dict[str, int] = {}
        for sequence, (ago, kind, ticker, amount) in enumerate(trades, start=1):
            close = provider.history(ticker)["close"]
            day, price = close.index[-ago].date(), float(close.iloc[-ago])
            if kind == "BUY":
                quantity = max(1, round(amount / price))
                held[ticker] = held.get(ticker, 0) + quantity
            else:
                quantity = max(1, round(held[ticker] * amount))
                held[ticker] -= quantity
            portfolio.transactions.append(
                Transaction(
                    sequence=sequence, ticker=ticker, kind=kind, trade_date=day, quantity=quantity,
                    price=round(price, 2), fees=round(max(1.0, quantity * price * 0.0005), 2),
                )
            )  # fmt: skip
        db.add(portfolio)
        db.flush()

    fill("Core holdings", "Sample portfolio of simulated companies", CORE_TRADES)
    fill("Growth ideas", "Smaller sample portfolio with higher risk", GROWTH_TRADES)
    for ticker, note in (
        ("AERQ.SIM", "Check margins after next results"),
        ("SLNV.SIM", "Debt level looks high"),
        ("OSTR.SIM", ""),
        ("GRSM.SIM", ""),
        ("KRTH.SIM", "No profit yet"),
    ):
        db.add(WatchlistItem(user_id=user.id, ticker=ticker, note=note))
    db.add(
        SavedScreen(
            user_id=user.id,
            name="Profitable growers",
            filters={"revenue_growth": {"min": 0.08}, "net_margin": {"min": 0.1}},
        )
    )
    from app.ai.sample_document import annual_report_pages

    title, pages = annual_report_pages(provider, "HLDN.SIM")
    digest = hashlib.sha256("".join(pages).encode()).hexdigest()
    DocumentService(db, user.id).ingest_pages(
        pages, title, "Annual report", "HLDN.SIM", digest, is_sample=True
    )
