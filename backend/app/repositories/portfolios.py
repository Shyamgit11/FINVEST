from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Portfolio, Transaction


class PortfolioRepository:
    """Every lookup is scoped to the owner; someone else's id behaves like a missing one."""

    def __init__(self, db: Session, user_id: str) -> None:
        self.db, self.user_id = db, user_id

    def list_all(self) -> list[Portfolio]:
        query = select(Portfolio).where(Portfolio.user_id == self.user_id).order_by(Portfolio.created_at)
        return list(self.db.scalars(query))

    def get(self, portfolio_id: str) -> Portfolio:
        query = select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == self.user_id)
        portfolio = self.db.scalar(query)
        if not portfolio:
            raise NotFoundError("Portfolio not found.")
        return portfolio

    def name_taken(self, name: str, exclude_id: str | None = None) -> bool:
        query = select(Portfolio.id).where(
            Portfolio.user_id == self.user_id, func.lower(Portfolio.name) == name.lower()
        )
        if exclude_id:
            query = query.where(Portfolio.id != exclude_id)
        return self.db.scalar(query) is not None

    def add(self, name: str, description: str) -> Portfolio:
        portfolio = Portfolio(user_id=self.user_id, name=name, description=description)
        self.db.add(portfolio)
        self.db.flush()
        return portfolio

    def next_sequence(self, portfolio_id: str) -> int:
        query = select(func.coalesce(func.max(Transaction.sequence), 0)).where(
            Transaction.portfolio_id == portfolio_id
        )
        return self.db.scalar(query) + 1
