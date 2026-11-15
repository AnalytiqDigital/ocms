"""Response cache for the course eligibility screening endpoint.

Eligibility pages are the heaviest read in the application: they join stored
evaluations, officers, ranks, and corps, and the dashboard reloads them for
every course it shows. The payload is identical for every user holding
``eligibility:read`` — it is not scoped to the caller — so a shared HTTP-level
cache is safe.

The middleware caches only ``GET {prefix}/courses/<id>/eligibility/results``.
A blanket "cache every GET" middleware is deliberately avoided: officer and
nomination payloads are role-scoped and must never be served across users.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable
from urllib.parse import urlencode

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.cache import COURSE_EPOCH, OFFICER_EPOCH, Cache, get_cache
from app.core.config import get_settings

logger = logging.getLogger("ocms.cache")

_CACHEABLE_HEADERS = ("content-type",)


class EligibilityCacheMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, cache: Cache | None = None) -> None:
        super().__init__(app)
        self.cache = cache or get_cache()
        settings = get_settings()
        prefix = settings.api_v1_prefix.rstrip("/")
        self._path_prefix = f"{prefix}/courses/"
        self._path_suffix = "/eligibility/results"

    def _course_id(self, request: Request) -> str | None:
        path = request.url.path
        if not path.startswith(self._path_prefix) or not path.endswith(self._path_suffix):
            return None
        candidate = path[len(self._path_prefix) : -len(self._path_suffix)]
        if not candidate or "/" in candidate:
            return None
        try:
            return str(uuid.UUID(candidate))
        except ValueError:
            return None

    async def _cache_key(self, course_id: str, request: Request) -> str | None:
        officer_epoch, course_epoch = await self.cache.versions(
            [OFFICER_EPOCH, COURSE_EPOCH.format(course_id=course_id)]
        )
        query = urlencode(sorted(request.query_params.multi_items()))
        return self.cache.key(
            "eligibility", course_id, officer_epoch, course_epoch, query or "default"
        )

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        course_id = self._course_id(request) if request.method == "GET" else None
        if course_id is None or not self.cache.enabled:
            return await call_next(request)
        if "no-cache" in request.headers.get("cache-control", "").lower():
            return await call_next(request)

        key = await self._cache_key(course_id, request)
        assert key is not None
        cached = await self.cache.get_text(key)
        if cached is not None:
            return Response(
                content=cached,
                media_type="application/json",
                headers={"X-Cache": "HIT"},
            )

        response = await call_next(request)
        if response.status_code != 200:
            return response
        content_type = response.headers.get("content-type", "")
        if "application/json" not in content_type:
            return response

        body = b"".join([chunk async for chunk in response.body_iterator])
        headers = {
            name: value
            for name, value in response.headers.items()
            if name.lower() in _CACHEABLE_HEADERS
        }
        headers["X-Cache"] = "MISS"
        try:
            await self.cache.set_text(key, body.decode("utf-8"))
        except (UnicodeDecodeError, OSError) as exc:
            logger.debug("Eligibility response was not cacheable: %s", exc)
        return Response(content=body, status_code=response.status_code, headers=headers)


__all__ = ["EligibilityCacheMiddleware"]
