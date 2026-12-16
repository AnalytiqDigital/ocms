"""RBAC catalogue: the single source of truth for roles and permissions."""

from dataclasses import dataclass
from enum import StrEnum


class RoleCode(StrEnum):
    SUPER_ADMIN = "super_admin"
    COURSE_ADMIN = "course_admin"
    PERSONNEL_ADMIN = "personnel_admin"
    APPROVING_AUTHORITY = "approving_authority"
    TRAINER = "trainer"
    OFFICER = "officer"
    READ_ONLY = "read_only"


class PermissionCode(StrEnum):
    DASHBOARD_VIEW = "dashboard:view"

    OFFICERS_READ = "officers:read"
    OFFICERS_WRITE = "officers:write"

    COURSES_READ = "courses:read"
    COURSES_WRITE = "courses:write"

    ELIGIBILITY_READ = "eligibility:read"
    ELIGIBILITY_MANAGE = "eligibility:manage"
    ELIGIBILITY_APPROVE = "eligibility:approve"

    NOMINATIONS_READ = "nominations:read"
    NOMINATIONS_CREATE = "nominations:create"
    NOMINATIONS_REVIEW = "nominations:review"
    NOMINATIONS_APPROVE = "nominations:approve"

    ASSIGNMENTS_READ = "assignments:read"
    ASSIGNMENTS_MANAGE = "assignments:manage"

    ATTENDANCE_READ = "attendance:read"
    ATTENDANCE_MANAGE = "attendance:manage"

    FEEDBACK_READ = "feedback:read"
    FEEDBACK_SUBMIT = "feedback:submit"
    FEEDBACK_MANAGE = "feedback:manage"
    FEEDBACK_PUBLISH = "feedback:publish"

    GRADES_READ = "grades:read"
    GRADES_MANAGE = "grades:manage"

    REPORTS_READ = "reports:read"
    REPORTS_EXPORT = "reports:export"

    NOTIFICATIONS_READ = "notifications:read"
    NOTIFICATIONS_MANAGE = "notifications:manage"

    USERS_READ = "users:read"
    USERS_MANAGE = "users:manage"
    ROLES_MANAGE = "roles:manage"
    AUDIT_READ = "audit:read"

    SETTINGS_READ = "settings:read"
    SETTINGS_MANAGE = "settings:manage"


@dataclass(frozen=True, slots=True)
class PermissionDefinition:
    code: PermissionCode
    name: str
    group: str
    description: str


@dataclass(frozen=True, slots=True)
class RoleDefinition:
    name: str
    description: str
    permissions: frozenset[PermissionCode]


def _permission(
    code: PermissionCode, name: str, group: str, description: str
) -> PermissionDefinition:
    return PermissionDefinition(code=code, name=name, group=group, description=description)


PERMISSION_CATALOG: tuple[PermissionDefinition, ...] = (
    _permission(
        PermissionCode.DASHBOARD_VIEW,
        "View dashboard",
        "Overview",
        "Access the command dashboard and its aggregate indicators.",
    ),
    _permission(
        PermissionCode.OFFICERS_READ,
        "View officers",
        "Personnel",
        "View officer profiles and service records.",
    ),
    _permission(
        PermissionCode.OFFICERS_WRITE,
        "Manage officers",
        "Personnel",
        "Create and update officer profiles and service records.",
    ),
    _permission(
        PermissionCode.COURSES_READ,
        "View courses",
        "Training",
        "View the course catalogue and course details.",
    ),
    _permission(
        PermissionCode.COURSES_WRITE,
        "Manage courses",
        "Training",
        "Create, update, and publish courses.",
    ),
    _permission(
        PermissionCode.ELIGIBILITY_READ,
        "View course eligibility",
        "Training",
        "View eligibility rules and eligibility outcomes.",
    ),
    _permission(
        PermissionCode.ELIGIBILITY_MANAGE,
        "Manage course eligibility",
        "Training",
        "Define eligibility rules and run eligibility assessments.",
    ),
    _permission(
        PermissionCode.ELIGIBILITY_APPROVE,
        "Approve eligibility exceptions",
        "Training",
        "Waive a failed or unverified eligibility criterion with an audit reason.",
    ),
    _permission(
        PermissionCode.NOMINATIONS_READ,
        "View nominations",
        "Training",
        "View course nominations and their status.",
    ),
    _permission(
        PermissionCode.NOMINATIONS_CREATE,
        "Create nominations",
        "Training",
        "Nominate officers for courses.",
    ),
    _permission(
        PermissionCode.NOMINATIONS_REVIEW,
        "Review nominations",
        "Training",
        "Screen and forward nominations for approval.",
    ),
    _permission(
        PermissionCode.NOMINATIONS_APPROVE,
        "Approve nominations",
        "Training",
        "Grant final approval or rejection of nominations.",
    ),
    _permission(
        PermissionCode.ASSIGNMENTS_READ,
        "View course assignments",
        "Training",
        "View course allocations and assignment records.",
    ),
    _permission(
        PermissionCode.ASSIGNMENTS_MANAGE,
        "Manage course assignments",
        "Training",
        "Allocate officers to courses and manage assignment records.",
    ),
    _permission(
        PermissionCode.ATTENDANCE_READ,
        "View attendance",
        "Training",
        "View attendance registers and participation records.",
    ),
    _permission(
        PermissionCode.ATTENDANCE_MANAGE,
        "Manage attendance",
        "Training",
        "Mark and amend attendance records.",
    ),
    _permission(
        PermissionCode.FEEDBACK_READ,
        "View feedback",
        "Assessment",
        "View course feedback and evaluation results.",
    ),
    _permission(
        PermissionCode.FEEDBACK_SUBMIT,
        "Submit feedback",
        "Assessment",
        "Submit course feedback as a participant.",
    ),
    _permission(
        PermissionCode.FEEDBACK_MANAGE,
        "Manage feedback",
        "Assessment",
        "Configure feedback instruments, review submissions, and manage internal remarks.",
    ),
    _permission(
        PermissionCode.FEEDBACK_PUBLISH,
        "Publish feedback",
        "Assessment",
        "Approve and publish reviewed participant feedback as a System Administrator.",
    ),
    _permission(
        PermissionCode.GRADES_READ,
        "View course grades",
        "Assessment",
        "View verified course grades on officer records.",
    ),
    _permission(
        PermissionCode.GRADES_MANAGE,
        "Record course grades",
        "Assessment",
        "Record and amend verified final course grades.",
    ),
    _permission(
        PermissionCode.REPORTS_READ,
        "View reports",
        "Insights",
        "Access operational and management reports.",
    ),
    _permission(
        PermissionCode.REPORTS_EXPORT,
        "Export reports",
        "Insights",
        "Export reports to approved file formats.",
    ),
    _permission(
        PermissionCode.NOTIFICATIONS_READ,
        "View notifications",
        "Insights",
        "View system and workflow notifications.",
    ),
    _permission(
        PermissionCode.NOTIFICATIONS_MANAGE,
        "Manage notifications",
        "Insights",
        "Configure and dispatch notifications.",
    ),
    _permission(
        PermissionCode.USERS_READ,
        "View users",
        "System",
        "View user accounts and role assignments.",
    ),
    _permission(
        PermissionCode.USERS_MANAGE,
        "Manage users",
        "System",
        "Create, update, suspend, and deactivate user accounts.",
    ),
    _permission(
        PermissionCode.ROLES_MANAGE,
        "Manage roles",
        "System",
        "Change role definitions and permission grants.",
    ),
    _permission(
        PermissionCode.AUDIT_READ,
        "View audit trail",
        "System",
        "Review security and administrative audit events.",
    ),
    _permission(
        PermissionCode.SETTINGS_READ,
        "View settings",
        "System",
        "View system configuration.",
    ),
    _permission(
        PermissionCode.SETTINGS_MANAGE,
        "Manage settings",
        "System",
        "Change system configuration.",
    ),
)

ALL_PERMISSIONS: frozenset[PermissionCode] = frozenset(
    definition.code for definition in PERMISSION_CATALOG
)

_READ_ONLY_PERMISSIONS = frozenset(
    {
        PermissionCode.DASHBOARD_VIEW,
        PermissionCode.OFFICERS_READ,
        PermissionCode.COURSES_READ,
        PermissionCode.ELIGIBILITY_READ,
        PermissionCode.NOMINATIONS_READ,
        PermissionCode.ASSIGNMENTS_READ,
        PermissionCode.ATTENDANCE_READ,
        PermissionCode.FEEDBACK_READ,
        PermissionCode.GRADES_READ,
        PermissionCode.REPORTS_READ,
        PermissionCode.REPORTS_EXPORT,
        PermissionCode.NOTIFICATIONS_READ,
        PermissionCode.SETTINGS_READ,
    }
)

ROLE_DEFINITIONS: dict[RoleCode, RoleDefinition] = {
    RoleCode.SUPER_ADMIN: RoleDefinition(
        name="Super Administrator",
        description="Unrestricted system access, including security and configuration.",
        permissions=ALL_PERMISSIONS,
    ),
    RoleCode.COURSE_ADMIN: RoleDefinition(
        name="Course Administrator",
        description="Owns course design, eligibility, nominations, and course delivery.",
        permissions=frozenset(
            {
                PermissionCode.DASHBOARD_VIEW,
                PermissionCode.OFFICERS_READ,
                PermissionCode.COURSES_READ,
                PermissionCode.COURSES_WRITE,
                PermissionCode.ELIGIBILITY_READ,
                PermissionCode.ELIGIBILITY_MANAGE,
                PermissionCode.ELIGIBILITY_APPROVE,
                PermissionCode.NOMINATIONS_READ,
                PermissionCode.NOMINATIONS_CREATE,
                PermissionCode.NOMINATIONS_REVIEW,
                PermissionCode.ASSIGNMENTS_READ,
                PermissionCode.ASSIGNMENTS_MANAGE,
                PermissionCode.ATTENDANCE_READ,
                PermissionCode.ATTENDANCE_MANAGE,
                PermissionCode.FEEDBACK_READ,
                PermissionCode.FEEDBACK_MANAGE,
                PermissionCode.GRADES_READ,
                PermissionCode.GRADES_MANAGE,
                PermissionCode.REPORTS_READ,
                PermissionCode.REPORTS_EXPORT,
                PermissionCode.NOTIFICATIONS_READ,
                PermissionCode.NOTIFICATIONS_MANAGE,
            }
        ),
    ),
    RoleCode.PERSONNEL_ADMIN: RoleDefinition(
        name="Personnel Administrator",
        description="Maintains officer records and originates nominations.",
        permissions=frozenset(
            {
                PermissionCode.DASHBOARD_VIEW,
                PermissionCode.OFFICERS_READ,
                PermissionCode.OFFICERS_WRITE,
                PermissionCode.COURSES_READ,
                PermissionCode.ELIGIBILITY_READ,
                PermissionCode.NOMINATIONS_READ,
                PermissionCode.NOMINATIONS_CREATE,
                PermissionCode.ASSIGNMENTS_READ,
                PermissionCode.GRADES_READ,
                PermissionCode.REPORTS_READ,
                PermissionCode.NOTIFICATIONS_READ,
            }
        ),
    ),
    RoleCode.APPROVING_AUTHORITY: RoleDefinition(
        name="Approving Authority",
        description="Reviews and approves nominations at the command level.",
        permissions=frozenset(
            {
                PermissionCode.DASHBOARD_VIEW,
                PermissionCode.OFFICERS_READ,
                PermissionCode.COURSES_READ,
                PermissionCode.ELIGIBILITY_READ,
                PermissionCode.ELIGIBILITY_APPROVE,
                PermissionCode.NOMINATIONS_READ,
                PermissionCode.NOMINATIONS_APPROVE,
                PermissionCode.ASSIGNMENTS_READ,
                PermissionCode.FEEDBACK_READ,
                PermissionCode.GRADES_READ,
                PermissionCode.REPORTS_READ,
                PermissionCode.REPORTS_EXPORT,
                PermissionCode.NOTIFICATIONS_READ,
            }
        ),
    ),
    RoleCode.TRAINER: RoleDefinition(
        name="Trainer",
        description="Delivers courses and manages attendance and participant feedback.",
        permissions=frozenset(
            {
                PermissionCode.DASHBOARD_VIEW,
                PermissionCode.OFFICERS_READ,
                PermissionCode.COURSES_READ,
                PermissionCode.ASSIGNMENTS_READ,
                PermissionCode.ATTENDANCE_READ,
                PermissionCode.ATTENDANCE_MANAGE,
                PermissionCode.FEEDBACK_READ,
                PermissionCode.FEEDBACK_MANAGE,
                PermissionCode.GRADES_READ,
                PermissionCode.REPORTS_READ,
                PermissionCode.NOTIFICATIONS_READ,
            }
        ),
    ),
    RoleCode.OFFICER: RoleDefinition(
        name="Officer",
        description="Views personal course opportunities, assignments, and records.",
        permissions=frozenset(
            {
                PermissionCode.DASHBOARD_VIEW,
                PermissionCode.COURSES_READ,
                PermissionCode.ELIGIBILITY_READ,
                PermissionCode.NOMINATIONS_READ,
                PermissionCode.ASSIGNMENTS_READ,
                PermissionCode.ATTENDANCE_READ,
                PermissionCode.FEEDBACK_READ,
                PermissionCode.FEEDBACK_SUBMIT,
                PermissionCode.GRADES_READ,
                PermissionCode.NOTIFICATIONS_READ,
            }
        ),
    ),
    RoleCode.READ_ONLY: RoleDefinition(
        name="Read-Only",
        description="Audit and oversight account with read-only access.",
        permissions=_READ_ONLY_PERMISSIONS,
    ),
}

PERMISSION_BY_CODE: dict[PermissionCode, PermissionDefinition] = {
    definition.code: definition for definition in PERMISSION_CATALOG
}
