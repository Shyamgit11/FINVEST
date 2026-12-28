from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DB, CurrentUser
from app.schemas.api import (
    PerformanceOut,
    PortfolioIn,
    PortfolioOut,
    PortfolioSummary,
    TransactionIn,
    TransactionOut,
)
from app.services.portfolios import PortfolioService

router = APIRouter(prefix="/portfolios", tags=["Portfolios and risk"])


def get_service(db: DB, user: CurrentUser) -> PortfolioService:
    return PortfolioService(db, user)


Service = Annotated[PortfolioService, Depends(get_service)]


@router.get("")
def list_portfolios(service: Service) -> list[PortfolioOut]:
    return [PortfolioOut.model_validate(p) for p in service.repo.list_all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_portfolio(body: PortfolioIn, service: Service) -> PortfolioOut:
    return PortfolioOut.model_validate(service.create(body))


@router.get("/compare")
def compare(service: Service) -> dict:
    return service.compare()


@router.put("/{portfolio_id}")
def update_portfolio(portfolio_id: str, body: PortfolioIn, service: Service) -> PortfolioOut:
    return PortfolioOut.model_validate(service.update(portfolio_id, body))


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio(portfolio_id: str, service: Service) -> None:
    service.delete(portfolio_id)


@router.get("/{portfolio_id}")
def summary(portfolio_id: str, service: Service) -> PortfolioSummary:
    return service.summary(portfolio_id)


@router.get("/{portfolio_id}/transactions")
def transactions(portfolio_id: str, service: Service) -> list[TransactionOut]:
    rows = service.repo.get(portfolio_id).transactions
    return [
        TransactionOut.model_validate(t)
        for t in sorted(rows, key=lambda t: (t.trade_date, t.sequence), reverse=True)
    ]


@router.post("/{portfolio_id}/transactions", status_code=status.HTTP_201_CREATED)
def add_transaction(portfolio_id: str, body: TransactionIn, service: Service) -> TransactionOut:
    return TransactionOut.model_validate(service.add_transaction(portfolio_id, body))


@router.delete("/{portfolio_id}/transactions/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(portfolio_id: str, transaction_id: str, service: Service) -> None:
    service.delete_transaction(portfolio_id, transaction_id)


@router.get("/{portfolio_id}/performance")
def performance(portfolio_id: str, service: Service) -> PerformanceOut:
    return service.performance(portfolio_id)


@router.get("/{portfolio_id}/risk")
def risk(
    portfolio_id: str,
    service: Service,
    user: CurrentUser,
    confidence: Annotated[float, Query(ge=0.9, le=0.995)] = 0.95,
    lookback: Annotated[int | None, Query(ge=60, le=1260)] = None,
    risk_free: Annotated[float | None, Query(ge=0, le=0.25)] = None,
) -> dict:
    return service.risk(
        portfolio_id,
        confidence,
        lookback or user.lookback_days,
        user.risk_free_rate if risk_free is None else risk_free,
    )
