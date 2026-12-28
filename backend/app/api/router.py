from fastapi import APIRouter, Depends

from app.api.deps import current_user
from app.api.routes import ai, auth, market, portfolios, research, system
from app.core.rate_limit import RateLimit

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(system.router)
api_router.include_router(auth.router)

# Everything below needs a signed-in user.
protected = [Depends(RateLimit("api", 300)), Depends(current_user)]
for module in (market, portfolios, research, ai):
    api_router.include_router(module.router, dependencies=protected)
