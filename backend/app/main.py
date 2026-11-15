"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.health import router as health_router
from app.api.middleware.cache import EligibilityCacheMiddleware
from app.api.v1.router import api_router
from app.core.cache import close_cache
from app.core.config import get_settings
from app.db.session import engine
from app.services.assessment import (
    AssessmentConflict,
    AssessmentValidationError,
    AttendanceNotFound,
    FeedbackLinkNotFound,
    FeedbackLinkUnavailable,
    FeedbackNotFound,
    FeedbackSubmissionError,
    FeedbackTransitionError,
    GradeNotFound,
)
from app.services.assignments import (
    AssignmentConflict,
    AssignmentNotFound,
)
from app.services.background import BackgroundDispatchError
from app.services.courses import (
    CourseConflict,
    CourseNotFound,
    CourseStatusError,
    CourseValidationError,
)
from app.services.gaps import GapBulkNominationError, GapRuleValidationError
from app.services.legacy import (
    LegacyDocumentConflict,
    LegacyDocumentNotFound,
    LegacyDocumentValidationError,
)
from app.services.nominations import (
    NominationConflict,
    NominationNotFound,
    NominationPermissionError,
    NominationTransitionError,
    NominationValidationError,
)
from app.services.ocr import OcrTimeout, OcrUnavailable, OcrUnsupportedFile
from app.services.officers import (
    OfficerConflict,
    OfficerNotFound,
    OfficerValidationError,
)
from app.services.users import (
    UserConflict,
    UserNotFound,
    UserValidationError,
)

logger = logging.getLogger("ocms")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting %s in %s mode", settings.app_name, settings.environment)
    yield
    await close_cache()
    await engine.dispose()
    logger.info("OCMS API shutdown complete")


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Authentication and administration API for the Nigerian Army "
            "Officers Courses Management System."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Cache first, CORS last: Starlette wraps middleware in reverse, so the
    # outermost middleware is the one added last. CORS must stay outermost so
    # cache HIT responses still carry the browser headers.
    application.add_middleware(EligibilityCacheMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    @application.exception_handler(OfficerNotFound)
    async def officer_not_found_handler(_: Request, exc: OfficerNotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(OfficerConflict)
    async def officer_conflict_handler(_: Request, exc: OfficerConflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(OfficerValidationError)
    async def officer_validation_handler(_: Request, exc: OfficerValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(LegacyDocumentNotFound)
    async def legacy_document_not_found_handler(
        _: Request, exc: LegacyDocumentNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(LegacyDocumentConflict)
    async def legacy_document_conflict_handler(
        _: Request, exc: LegacyDocumentConflict
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(LegacyDocumentValidationError)
    async def legacy_document_validation_handler(
        _: Request, exc: LegacyDocumentValidationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(OcrUnavailable)
    async def ocr_unavailable_handler(_: Request, exc: OcrUnavailable) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @application.exception_handler(OcrTimeout)
    async def ocr_timeout_handler(_: Request, exc: OcrTimeout) -> JSONResponse:
        return JSONResponse(status_code=504, content={"detail": str(exc)})

    @application.exception_handler(OcrUnsupportedFile)
    async def ocr_unsupported_file_handler(
        _: Request, exc: OcrUnsupportedFile
    ) -> JSONResponse:
        return JSONResponse(status_code=415, content={"detail": str(exc)})

    @application.exception_handler(GapRuleValidationError)
    async def gap_rule_validation_handler(
        _: Request, exc: GapRuleValidationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(GapBulkNominationError)
    async def gap_bulk_nomination_handler(
        _: Request, exc: GapBulkNominationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(CourseNotFound)
    async def course_not_found_handler(_: Request, exc: CourseNotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(CourseConflict)
    async def course_conflict_handler(_: Request, exc: CourseConflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(CourseValidationError)
    async def course_validation_handler(_: Request, exc: CourseValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(CourseStatusError)
    async def course_status_handler(_: Request, exc: CourseStatusError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(UserNotFound)
    async def user_not_found_handler(
        _: Request, exc: UserNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(UserConflict)
    async def user_conflict_handler(
        _: Request, exc: UserConflict
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(UserValidationError)
    async def user_validation_handler(
        _: Request, exc: UserValidationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(NominationNotFound)
    async def nomination_not_found_handler(
        _: Request, exc: NominationNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(AssignmentNotFound)
    async def assignment_not_found_handler(
        _: Request, exc: AssignmentNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(AssignmentConflict)
    async def assignment_conflict_handler(
        _: Request, exc: AssignmentConflict
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(BackgroundDispatchError)
    async def background_dispatch_handler(
        _: Request, exc: BackgroundDispatchError
    ) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @application.exception_handler(NominationConflict)
    async def nomination_conflict_handler(
        _: Request, exc: NominationConflict
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(NominationTransitionError)
    async def nomination_transition_handler(
        _: Request, exc: NominationTransitionError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(NominationPermissionError)
    async def nomination_permission_handler(
        _: Request, exc: NominationPermissionError
    ) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @application.exception_handler(NominationValidationError)
    async def nomination_validation_handler(
        _: Request, exc: NominationValidationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(AttendanceNotFound)
    async def attendance_not_found_handler(
        _: Request, exc: AttendanceNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(FeedbackNotFound)
    async def feedback_not_found_handler(
        _: Request, exc: FeedbackNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(GradeNotFound)
    async def grade_not_found_handler(
        _: Request, exc: GradeNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(FeedbackLinkNotFound)
    async def feedback_link_not_found_handler(
        _: Request, exc: FeedbackLinkNotFound
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(FeedbackLinkUnavailable)
    async def feedback_link_unavailable_handler(
        _: Request, exc: FeedbackLinkUnavailable
    ) -> JSONResponse:
        return JSONResponse(status_code=410, content={"detail": str(exc)})

    @application.exception_handler(AssessmentConflict)
    async def assessment_conflict_handler(
        _: Request, exc: AssessmentConflict
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(FeedbackTransitionError)
    async def feedback_transition_handler(
        _: Request, exc: FeedbackTransitionError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @application.exception_handler(AssessmentValidationError)
    async def assessment_validation_handler(
        _: Request, exc: AssessmentValidationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(FeedbackSubmissionError)
    async def feedback_submission_handler(
        _: Request, exc: FeedbackSubmissionError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/health",
        }

    return application


app = create_app()
