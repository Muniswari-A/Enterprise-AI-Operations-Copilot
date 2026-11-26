from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.departments import router as departments_router
from app.api.v1.employees import router as employees_router
from app.api.v1.hr import router as hr_router
from app.api.v1.emails import router as emails_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.ai import router as ai_router
from app.api.v1.admin import router as admin_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(departments_router)
api_v1_router.include_router(employees_router)
api_v1_router.include_router(hr_router)
api_v1_router.include_router(emails_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(admin_router)

__all__ = ["api_v1_router"]
