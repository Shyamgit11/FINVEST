"""Screener, saved screens and watchlist."""

from typing import Annotated

from fastapi import APIRouter, Path, status
from sqlalchemy import func, select

from app.api.deps import DB, CurrentUser
from app.core.errors import AppError, ConflictError, NotFoundError
from app.models import SavedScreen, WatchlistItem
from app.providers import get_provider
from app.schemas.api import (
    SavedScreenIn,
    SavedScreenOut,
    ScreenRequest,
    ScreenResult,
    WatchlistIn,
    WatchlistRow,
)
from app.services import market

router = APIRouter(tags=["Screener and watchlist"])
TickerPath = Annotated[str, Path(pattern=r"^[A-Za-z0-9][A-Za-z0-9.\-]{0,14}$")]


@router.post("/screener")
def run_screen(body: ScreenRequest) -> ScreenResult:
    return market.screen(body)


@router.get("/screens")
def list_screens(db: DB, user: CurrentUser) -> list[SavedScreenOut]:
    rows = db.scalars(select(SavedScreen).where(SavedScreen.user_id == user.id).order_by(SavedScreen.name))
    return [SavedScreenOut.model_validate(r) for r in rows]


@router.post("/screens", status_code=status.HTTP_201_CREATED)
def save_screen(body: SavedScreenIn, db: DB, user: CurrentUser) -> SavedScreenOut:
    names = [n.lower() for n in db.scalars(select(SavedScreen.name).where(SavedScreen.user_id == user.id))]
    if body.name.lower() in names:
        raise ConflictError("You already have a saved filter with this name.")
    if len(names) >= 30:
        raise ConflictError("You can keep up to 30 saved filters.")
    screen = SavedScreen(user_id=user.id, name=body.name, filters=body.filters.model_dump())
    db.add(screen)
    db.commit()
    return SavedScreenOut.model_validate(screen)


@router.delete("/screens/{screen_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_screen(screen_id: str, db: DB, user: CurrentUser) -> None:
    screen = db.scalar(select(SavedScreen).where(SavedScreen.id == screen_id, SavedScreen.user_id == user.id))
    if not screen:
        raise NotFoundError("Saved filter not found.")
    db.delete(screen)
    db.commit()


@router.get("/watchlist")
def watchlist(db: DB, user: CurrentUser) -> list[WatchlistRow]:
    items = db.scalars(
        select(WatchlistItem).where(WatchlistItem.user_id == user.id).order_by(WatchlistItem.created_at)
    ).all()
    known = {s.ticker: s for s in market.snapshots()} if items else {}
    provider = get_provider()
    rows = []
    for item in items:
        name, quote, spark = item.ticker, None, []
        try:
            name = provider.profile(item.ticker).name
            frame = provider.history(item.ticker)
            quote = market.quote_from_history(item.ticker, name, frame)
            spark = frame["close"].iloc[-60:].tolist()
        except AppError:
            pass  # the row stays, without a price
        rows.append(
            WatchlistRow(
                ticker=item.ticker, name=name, note=item.note, quote=quote, snapshot=known.get(item.ticker),
                sparkline=spark,
            )
        )  # fmt: skip
    return rows


@router.put("/watchlist/{ticker}", status_code=status.HTTP_204_NO_CONTENT)
def add_to_watchlist(ticker: TickerPath, body: WatchlistIn, db: DB, user: CurrentUser) -> None:
    symbol = get_provider().profile(ticker).ticker
    item = db.get(WatchlistItem, (user.id, symbol))
    if item:
        item.note = body.note
    else:
        total = db.scalar(select(func.count()).where(WatchlistItem.user_id == user.id))
        if total >= 100:
            raise ConflictError("A watchlist can hold up to 100 companies.")
        db.add(WatchlistItem(user_id=user.id, ticker=symbol, note=body.note))
    db.commit()


@router.delete("/watchlist/{ticker}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_watchlist(ticker: TickerPath, db: DB, user: CurrentUser) -> None:
    item = db.get(WatchlistItem, (user.id, ticker.upper()))
    if item:
        db.delete(item)
        db.commit()
