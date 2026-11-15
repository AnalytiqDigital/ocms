"""Seed a deployed OCMS database: RBAC catalogue, reference data, and one Super Admin.

Run from the backend directory with DATABASE_URL pointing at the target database:

    python -m scripts.seed_deployment --email you@example.org --password "..." \
        --first-name Amaka --last-name Obi --rank Colonel

Run `alembic upgrade head` against the same DATABASE_URL first: this script fills
tables, it never creates them.
"""

import argparse
import asyncio
import sys
from dataclasses import dataclass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.db.seed import SeedSummary, seed_database
from app.db.session import SessionLocal, engine

MIN_PASSWORD_LENGTH = 12
DEFAULT_SUPER_ADMIN_PASSWORD = str(
    Settings.model_fields["seed_super_admin_password"].default
)
EMAIL_ADAPTER = TypeAdapter(EmailStr)


class SeedConfigurationError(RuntimeError):
    """Raised before touching the database when the supplied seed input is unsafe."""


@dataclass(frozen=True, slots=True)
class SeedOverrides:
    email: str | None = None
    password: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    rank: str | None = None
    allow_default_password: bool = False


@dataclass(frozen=True, slots=True)
class SeedCredentials:
    email: str
    password: str
    first_name: str
    last_name: str
    rank: str


def resolve_credentials(overrides: SeedOverrides, settings: Settings) -> SeedCredentials:
    raw_email = (overrides.email or settings.seed_super_admin_email).strip().lower()
    password = overrides.password or settings.seed_super_admin_password
    first_name = (overrides.first_name or settings.seed_super_admin_first_name).strip()
    last_name = (overrides.last_name or settings.seed_super_admin_last_name).strip()
    rank = (overrides.rank or settings.seed_super_admin_rank).strip()

    try:
        email = str(EMAIL_ADAPTER.validate_python(raw_email))
    except ValidationError:
        raise SeedConfigurationError(
            f"{raw_email!r} is not a usable e-mail address."
        ) from None

    if len(password) < MIN_PASSWORD_LENGTH:
        raise SeedConfigurationError(
            f"The Super Admin password must be at least {MIN_PASSWORD_LENGTH} characters."
        )

    if password == DEFAULT_SUPER_ADMIN_PASSWORD and not overrides.allow_default_password:
        raise SeedConfigurationError(
            "the shipped development password is public. Pass --password with a unique "
            "value, or --allow-default-password if this database is a throwaway test target."
        )

    if not first_name or not last_name or not rank:
        raise SeedConfigurationError("First name, last name, and rank must all be set.")

    return SeedCredentials(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        rank=rank,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.seed_deployment",
        description=(
            "Seed roles, permissions, Nigerian Army reference data, the course "
            "catalogue, and one Super Admin account."
        ),
    )
    parser.add_argument(
        "--email",
        help="Super Admin e-mail. Defaults to SEED_SUPER_ADMIN_EMAIL.",
    )
    parser.add_argument(
        "--password",
        help=(
            "Super Admin password (min 12 characters). Prefer setting "
            "SEED_SUPER_ADMIN_PASSWORD in the environment to keep it out of "
            "shell history."
        ),
    )
    parser.add_argument("--first-name", help="Defaults to SEED_SUPER_ADMIN_FIRST_NAME.")
    parser.add_argument("--last-name", help="Defaults to SEED_SUPER_ADMIN_LAST_NAME.")
    parser.add_argument("--rank", help="Defaults to SEED_SUPER_ADMIN_RANK.")
    parser.add_argument(
        "--allow-default-password",
        action="store_true",
        help="Permit the shipped development password. Throwaway test databases only.",
    )
    return parser


async def run_seed(overrides: SeedOverrides) -> SeedSummary:
    settings = get_settings()
    credentials = resolve_credentials(overrides, settings)
    target = make_url(settings.database_url).host or "unknown host"

    print(f"Seeding {target} with Super Admin {credentials.email} ...")
    try:
        async with SessionLocal() as session:
            return await seed_database(
                session,
                admin_email=credentials.email,
                admin_password=credentials.password,
                admin_first_name=credentials.first_name,
                admin_last_name=credentials.last_name,
                admin_rank=credentials.rank,
            )
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    overrides = SeedOverrides(
        email=args.email,
        password=args.password,
        first_name=args.first_name,
        last_name=args.last_name,
        rank=args.rank,
        allow_default_password=args.allow_default_password,
    )

    try:
        summary = asyncio.run(run_seed(overrides))
    except SeedConfigurationError as exc:
        print(f"Refusing to seed: {exc}", file=sys.stderr)
        return 2
    except SQLAlchemyError as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        print(
            "Check DATABASE_URL, that the database is reachable, and that "
            "`alembic upgrade head` has already run against it.",
            file=sys.stderr,
        )
        return 1

    print(
        f"Seed complete: {summary.roles} roles, {summary.permissions} permissions, "
        f"{summary.ranks} ranks, {summary.corps} corps, {summary.departments} departments, "
        f"{summary.units} units, {summary.officer_types} officer types, "
        f"{summary.course_categories} course categories, {summary.courses} courses "
        f"({summary.courses_created} created this run)."
    )
    state = "created" if summary.admin_created else "already existed"
    print(f"Super administrator {state}: {summary.admin_email}")
    if summary.admin_created:
        print("Sign in, then replace this password from the Administration screens.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
