"""Router bundle mounted by the shared FastAPI application."""

from fastapi import APIRouter

from telangana.routes.telangana import router as platform_router

router = APIRouter()
router.include_router(platform_router)
