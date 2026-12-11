"""Administration API router assembled from focused domain modules."""

from fastapi import APIRouter

from .admin_auth import router as auth_router
from .admin_catalog import router as catalog_router
from .admin_orders import router as orders_router
from .admin_promotions import router as promotions_router
from .admin_content import router as content_router
from .admin_home import router as home_router
from .admin_security import router as security_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(catalog_router)
router.include_router(promotions_router)
router.include_router(orders_router)
router.include_router(content_router)
router.include_router(home_router)
router.include_router(security_router)
