import re
from functools import lru_cache
from typing import Literal

from pydantic import EmailStr, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Nigerian Army OCMS API"
    app_version: str = "0.1.0"
    environment: Literal["local", "test", "staging", "production"] = "local"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://ocms:ocms_dev_password@localhost:5432/ocms"
    db_echo: bool = False

    jwt_secret_key: str = Field(
        default="dev-only-insecure-secret-replace-before-any-deployment",
        min_length=32,
    )
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=5, le=480)
    session_cookie_name: str = "ocms_session"
    # Set to "none" when the SPA and the API are served from different sites
    # (for example two *.vercel.app projects). "none" requires HTTPS, which
    # Vercel provides, and only takes effect together with `secure`.
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    # ``None`` derives the flag from ``environment`` (staging/production are
    # secure). A LAN pilot served over plain HTTP has to set this to ``false``:
    # browsers silently drop Secure cookies set from an http:// origin, which
    # otherwise looks like a successful login that is immediately logged out.
    session_cookie_secure: bool | None = None

    # Session hardening. The idle window is enforced server-side from the token
    # issue time and extended by /auth/session/refresh; the absolute timeout caps
    # a session's total lifetime no matter how active the user is.
    session_ip_binding: bool = True
    trust_forwarded_for: bool = False
    session_idle_timeout_minutes: int = Field(default=15, ge=1, le=120)
    session_absolute_timeout_minutes: int = Field(default=720, ge=5, le=1440)

    # TOTP second factor. Enrolment is always available; enforcement is a
    # deployment policy so existing accounts are not locked out during rollout.
    totp_issuer: str = "Nigerian Army OCMS"
    totp_encryption_key: str | None = None
    totp_challenge_expire_minutes: int = Field(default=5, ge=1, le=15)
    two_factor_required_roles: str = ""

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Command-day boundaries (nomination windows, postings, promotions) follow
    # this zone; stored timestamps stay in UTC.
    business_timezone: str = "Africa/Lagos"
    feedback_link_expire_hours: int = Field(default=168, ge=1, le=720)

    # SMTP is deployment-managed. These values are never exposed by the API;
    # the Settings workspace reports configuration status and can send a test.
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from_email: EmailStr | None = None
    smtp_from_name: str = "OCMS"
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout_seconds: int = Field(default=15, ge=1, le=60)

    # Read-through cache for eligibility screening results. ``auto`` prefers
    # Redis and quietly degrades to a process-local store when Redis is down;
    # ``memory`` and ``disabled`` exist for tests and single-process runs.
    redis_url: str = "redis://localhost:6379/0"
    cache_backend: Literal["auto", "redis", "memory", "disabled"] = "auto"
    cache_key_prefix: str = "ocms"
    eligibility_cache_ttl_seconds: int = Field(default=60, ge=0, le=3600)

    # Celery background processing. Broker and result store default to the
    # Redis instance above; compose overrides them with separate logical DBs.
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None
    celery_task_always_eager: bool = False
    celery_task_eager_propagates: bool = False
    celery_worker_concurrency: int = Field(default=2, ge=1, le=32)
    audit_partition_months_ahead: int = Field(default=6, ge=1, le=36)

    # Legacy certificate OCR. Tesseract is an external binary; when it is not
    # installed the endpoint reports 503 instead of failing the request
    # silently. TESSERACT_CMD points at a non-PATH install (e.g. Windows).
    tesseract_cmd: str | None = None
    ocr_languages: str = "eng"
    ocr_max_upload_mb: int = Field(default=10, ge=1, le=25)
    ocr_timeout_seconds: int = Field(default=20, ge=1, le=120)
    ocr_min_characters: int = Field(default=24, ge=0, le=500)

    # Deliberately a plain string: this is only read by the seed scripts, and an
    # invalid value must fail the seed, not abort API startup for every request.
    # `.local` is a reserved TLD that pydantic's e-mail validator rejects, so the
    # shipped default uses `.lan`, which is valid but never routes off the LAN.
    seed_super_admin_email: str = "admin@ocms.lan"
    seed_super_admin_password: str = Field(default="Admin@OCMS2026", min_length=12)
    seed_super_admin_first_name: str = "System"
    seed_super_admin_last_name: str = "Administrator"
    seed_super_admin_rank: str = "Colonel"
    seed_second_super_admin_email: EmailStr | None = None
    seed_second_super_admin_password: SecretStr | None = None

    @model_validator(mode="after")
    def validate_smtp_transport(self) -> "Settings":
        if self.smtp_use_tls and self.smtp_use_ssl:
            raise ValueError("SMTP_USE_TLS and SMTP_USE_SSL cannot both be enabled.")
        return self

    @field_validator(
        "smtp_host", "smtp_username", "smtp_from_email", mode="before"
    )
    @classmethod
    def normalize_optional_smtp_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("smtp_password", mode="before")
    @classmethod
    def normalize_optional_smtp_password(cls, value: object) -> object:
        if value == "":
            return None
        return value

    @field_validator("database_url")
    @classmethod
    def normalize_async_driver(cls, value: str) -> str:
        if value.startswith("postgresql://"):
            value = value.replace("postgresql://", "postgresql+asyncpg://", 1)
        elif value.startswith("postgres://"):
            value = value.replace("postgres://", "postgresql+asyncpg://", 1)
        elif value.startswith("sqlite://") and "+aiosqlite" not in value:
            value = value.replace("sqlite://", "sqlite+aiosqlite://", 1)

        # Managed Postgres providers hand out libpq-style URLs (`?sslmode=require`).
        # asyncpg rejects that keyword, so translate it to its `ssl` equivalent.
        if value.startswith("postgresql+asyncpg://"):
            parsed_url = make_url(value)
            if "channel_binding" in parsed_url.query:
                value = parsed_url.difference_update_query(
                    ["channel_binding"]
                ).render_as_string(hide_password=False)
            value = re.sub(r"([?&])sslmode=", r"\1ssl=", value)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def access_token_expire_seconds(self) -> int:
        return self.access_token_expire_minutes * 60

    @property
    def session_idle_timeout_seconds(self) -> int:
        return self.session_idle_timeout_minutes * 60

    @property
    def two_factor_required_role_codes(self) -> frozenset[str]:
        return frozenset(
            code.strip().lower()
            for code in self.two_factor_required_roles.split(",")
            if code.strip()
        )

    @property
    def feedback_link_expire_seconds(self) -> int:
        return self.feedback_link_expire_hours * 3600

    @property
    def ocr_max_upload_bytes(self) -> int:
        return self.ocr_max_upload_mb * 1024 * 1024

    @property
    def cache_enabled(self) -> bool:
        return self.cache_backend != "disabled" and self.eligibility_cache_ttl_seconds > 0

    @property
    def broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def result_backend_url(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def is_local(self) -> bool:
        return self.environment == "local"

    @property
    def secure_session_cookie(self) -> bool:
        if self.session_cookie_secure is not None:
            return self.session_cookie_secure
        return self.environment in {"staging", "production"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
