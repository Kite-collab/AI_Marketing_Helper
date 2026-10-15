from fastapi import APIRouter
from app.api.routes import businesses, runs, knowledge

api_router = APIRouter()
api_router.include_router(businesses.router)
api_router.include_router(runs.router)
api_router.include_router(knowledge.router)

__all__ = ["api_router"]
