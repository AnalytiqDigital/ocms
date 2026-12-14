"""PT-8 acceptance tests: Vercel deployment config, seed guard, cookie policy."""

import json
import os
import re
import subprocess
import sys
import tomllib
from importlib import import_module
from pathlib import Path

import pytest
from fastapi import FastAPI, Response

from app.api.v1 import auth
from app.core.config import Settings
from scripts.seed_deployment import (
    DEFAULT_SUPER_ADMIN_PASSWORD,
    SeedConfigurationError,
    SeedOverrides,
    resolve_credentials,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_ROOT = BACKEND_ROOT.parent / "frontend"
REPOSITORY_ROOT = BACKEND_ROOT.parent

NEON_STYLE_URL = (
    "postgresql://ocms:pw@ep-cool-db.eu-central-1.aws.neon.tech/ocms?sslmode=require"
)
NEON_STYLE_ASYNC_URL = (
    "postgresql+asyncpg://ocms:pw@ep-cool-db.eu-central-1.aws.neon.tech/ocms?ssl=require"
)


def _load_toml(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _requirement_names(requirements: list[str]) -> set[str]:
    names: set[str] = set()
    for requirement in requirements:
        entry = requirement.strip()
        if not entry or entry.startswith("#"):
            continue
        name = entry.split("[", 1)[0]
        for delimiter in ("<", ">", "=", "!", "~", ";", " "):
            name = name.split(delimiter, 1)[0]
        names.add(name.lower().replace("_", "-"))
    return names


def test_requirements_txt_mirrors_pyproject_runtime_dependencies() -> None:
    """PT-8.02: the manifest Vercel installs matches the declared runtime set."""
    pyproject = _load_toml(BACKEND_ROOT / "pyproject.toml")
    requirements = (BACKEND_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()

    declared = _requirement_names(pyproject["project"]["dependencies"])
    installed = _requirement_names(requirements)

    assert declared == installed


def test_vercel_entrypoint_resolves_to_the_fastapi_app() -> None:
    """PT-8.01: the module Vercel loads exposes the ASGI application."""
    pyproject = _load_toml(BACKEND_ROOT / "pyproject.toml")
    entrypoint = pyproject["tool"]["vercel"]["entrypoint"]

    module_path, _, attribute = entrypoint.partition(":")
    application = getattr(import_module(module_path), attribute)

    assert isinstance(application, FastAPI)


def test_backend_vercel_json_configures_the_entrypoint_function() -> None:
    """PT-8.01: the function key matches the resolved entrypoint file."""
    config = json.loads((BACKEND_ROOT / "vercel.json").read_text(encoding="utf-8"))

    assert (BACKEND_ROOT / "app" / "main.py").is_file()
    assert config["functions"]["app/main.py"]["maxDuration"] == 60


def test_frontend_vercel_json_builds_and_serves_the_spa() -> None:
    """PT-8.01: Vite output is published and deep links fall back to index.html."""
    config = json.loads((FRONTEND_ROOT / "vercel.json").read_text(encoding="utf-8"))
    package = json.loads((FRONTEND_ROOT / "package.json").read_text(encoding="utf-8"))

    assert config["framework"] == "vite"
    assert config["outputDirectory"] == "dist"
    assert config["buildCommand"] == "npm run build"
    assert config["buildCommand"].split()[-1] in package["scripts"]
    assert {"source": "/(.*)", "destination": "/index.html"} in config["rewrites"]
    assert (FRONTEND_ROOT / "index.html").is_file()


def test_root_vercel_json_configures_multi_service_import() -> None:
    """The repository root manifest must expose the Vite and FastAPI services."""
    config = json.loads((REPOSITORY_ROOT / "vercel.json").read_text(encoding="utf-8"))
    services = config["services"]

    assert "framework" not in config
    assert "type" not in services["web"]
    assert "type" not in services["api"]
    assert "workspace" not in services["web"]
    assert "workspace" not in services["api"]
    assert "mount" not in services["web"]
    assert "mount" not in services["api"]
    assert "maxDuration" not in services["api"]
    assert "excludeFiles" not in services["api"]
    assert services["web"]["root"] == "frontend"
    assert services["web"]["framework"] == "vite"
    assert services["web"]["rewrites"] == [
        {"source": "/(.*)", "destination": "/index.html"}
    ]
    assert services["api"]["root"] == "backend"
    assert services["api"]["framework"] == "fastapi"
    assert services["api"]["functions"]["app/main.py"]["maxDuration"] == 60
    assert config["rewrites"] == [
        {
            "source": "/api/health",
            "destination": {"service": "api", "path": "/health"},
        },
        {"source": "/api/(.*)", "destination": {"service": "api"}},
        {"source": "/(.*)", "destination": {"service": "web"}},
    ]


def test_seed_script_refuses_the_shipped_password() -> None:
    """PT-8.03: a public default password never reaches a deployed database."""
    settings = Settings(environment="production")

    with pytest.raises(SeedConfigurationError, match="shipped development password"):
        resolve_credentials(SeedOverrides(password=DEFAULT_SUPER_ADMIN_PASSWORD), settings)

    credentials = resolve_credentials(
        SeedOverrides(password=DEFAULT_SUPER_ADMIN_PASSWORD, allow_default_password=True),
        settings,
    )

    assert credentials.password == DEFAULT_SUPER_ADMIN_PASSWORD


def test_seed_script_validates_password_length_and_email() -> None:
    """PT-8.03: malformed credentials fail before any database connection."""
    settings = Settings(environment="local")

    with pytest.raises(SeedConfigurationError, match="at least 12"):
        resolve_credentials(SeedOverrides(password="Short@1"), settings)

    with pytest.raises(SeedConfigurationError, match="e-mail"):
        resolve_credentials(
            SeedOverrides(email="not-an-email", password="LongEnough@2026"), settings
        )

    credentials = resolve_credentials(
        SeedOverrides(email="  OCMS.Admin@Example.ORG ", password="LongEnough@2026"),
        settings,
    )

    assert credentials.email == "ocms.admin@example.org"
    assert credentials.first_name
    assert credentials.last_name
    assert credentials.rank


def test_shipped_seed_email_defaults_are_usable_addresses() -> None:
    """PT-8.03: the default address must survive validation on a real deployment.

    ``.local`` is a reserved TLD that pydantic rejects, and an invalid
    ``SEED_SUPER_ADMIN_EMAIL`` used to abort API startup instead of the seed.
    """
    default_email = Settings.model_fields["seed_super_admin_email"].default
    assert default_email == "admin@ocms.lan"

    setup_script = (BACKEND_ROOT.parent / "deploy" / "setup.sh").read_text(encoding="utf-8")
    setup_default = re.search(r'ADMIN_EMAIL="([^"$]+)"', setup_script)
    assert setup_default is not None

    for candidate in (default_email, setup_default.group(1)):
        assert (
            resolve_credentials(
                SeedOverrides(email=candidate, password="Deploy-Only@2026"), Settings()
            ).email
            == default_email
        )

    with pytest.raises(SeedConfigurationError, match="e-mail"):
        resolve_credentials(
            SeedOverrides(email="admin@ocms.local", password="Deploy-Only@2026"), Settings()
        )


def test_session_cookie_follows_the_configured_samesite_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PT-8.04: cross-site deployments get SameSite=None on a Secure cookie."""
    monkeypatch.setattr(
        auth, "_settings", Settings(environment="production", session_cookie_samesite="none")
    )
    response = Response()

    auth._set_session_cookie(response, "token-value")

    header = response.headers["set-cookie"].lower()
    assert "samesite=none" in header
    assert "secure" in header
    assert "httponly" in header


def test_session_cookie_defaults_to_lax_for_local_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PT-8.04: the local default stays SameSite=Lax without Secure."""
    monkeypatch.setattr(auth, "_settings", Settings(environment="local"))
    response = Response()

    auth._set_session_cookie(response, "token-value")

    header = response.headers["set-cookie"].lower()
    assert "samesite=lax" in header
    assert "secure" not in header


def test_session_cookie_secure_can_be_overridden_for_an_http_lan_pilot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PT-8.04: production over plain HTTP needs an explicit Secure opt-out."""
    monkeypatch.setattr(
        auth,
        "_settings",
        Settings(environment="production", session_cookie_secure=False),
    )
    response = Response()

    auth._set_session_cookie(response, "token-value")

    assert "secure" not in response.headers["set-cookie"].lower()


def test_managed_postgres_urls_are_normalised_for_asyncpg() -> None:
    """PT-8.05: provider connection strings pasted verbatim still connect."""
    settings = Settings(database_url=NEON_STYLE_URL)

    assert settings.database_url == NEON_STYLE_ASYNC_URL

    extra = Settings(database_url=f"{NEON_STYLE_URL}&application_name=ocms")

    assert extra.database_url.endswith("?ssl=require&application_name=ocms")

    neon_pooler = Settings(
        database_url=f"{NEON_STYLE_URL}&channel_binding=require"
    )
    assert neon_pooler.database_url == NEON_STYLE_ASYNC_URL


def test_serverless_engine_uses_a_null_pool() -> None:
    """PT-8.05: Vercel invocations must not hold a connection pool open."""
    env = {
        **os.environ,
        "VERCEL": "1",
        "DATABASE_URL": "postgresql+asyncpg://ocms:pw@127.0.0.1:5432/ocms",
    }

    probe = "from app.db.session import engine; print(type(engine.pool).__name__)"
    result = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.strip() == "NullPool"
