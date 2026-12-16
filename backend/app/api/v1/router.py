"""Versioned API router assembly."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    assignments,
    attendance,
    audit,
    auth,
    courses,
    dashboard,
    feedback,
    gaps,
    grades,
    legacy,
    nominations,
    officers,
    public_feedback,
    reports,
    settings,
    tasks,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(dashboard.router)
api_router.include_router(audit.router)
api_router.include_router(reports.router)
api_router.include_router(tasks.router)
api_router.include_router(officers.router)
api_router.include_router(courses.router)
api_router.include_router(nominations.router)
api_router.include_router(assignments.router)
api_router.include_router(attendance.router)
api_router.include_router(feedback.router)
api_router.include_router(grades.router)
api_router.include_router(public_feedback.router)
api_router.include_router(legacy.router)
api_router.include_router(gaps.router)
api_router.include_router(settings.router)
