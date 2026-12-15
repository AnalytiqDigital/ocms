import {
  BarChart3,
  Bell,
  CalendarCheck2,
  ClipboardCheck,
  ClipboardList,
  GraduationCap,
  LayoutDashboard,
  MessageSquareText,
  ScrollText,
  Settings,
  ShieldCheck,
  TrendingUp,
  UserRoundCheck,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  label: string
  to: string
  icon: LucideIcon
  permission: string
  description: string
}

export interface NavSection {
  label: string
  items: NavItem[]
}

export const NAV_SECTIONS: NavSection[] = [
  {
    label: 'Command',
    items: [
      {
        label: 'Dashboard',
        to: '/',
        icon: LayoutDashboard,
        permission: 'dashboard:view',
        description:
          'Command overview of officer training, nominations, and course delivery.',
      },
      {
        label: 'Officers',
        to: '/officers',
        icon: UsersRound,
        permission: 'officers:read',
        description:
          'Officer profiles, service records, course history, and readiness.',
      },
      {
        label: 'Courses',
        to: '/courses',
        icon: GraduationCap,
        permission: 'courses:read',
        description:
          'Course catalogue, capacity, scheduling, and publication status.',
      },
    ],
  },
  {
    label: 'Training Operations',
    items: [
      {
        label: 'Course Eligibility',
        to: '/course-eligibility',
        icon: ClipboardCheck,
        permission: 'eligibility:read',
        description:
          'Eligibility criteria and qualification checks for each course.',
      },
      {
        label: 'Gap Analysis',
        to: '/gap-analysis',
        icon: TrendingUp,
        permission: 'eligibility:read',
        description:
          'Officers overdue for the mandatory course required by their rank cohort.',
      },
      {
        label: 'Nominations & Approvals',
        to: '/nominations',
        icon: UserRoundCheck,
        permission: 'nominations:read',
        description:
          'Course-eligible officers, bulk nominations, and auditable approval workflow.',
      },
      {
        label: 'Assignments & Rosters',
        to: '/course-assignments',
        icon: CalendarCheck2,
        permission: 'assignments:read',
        description:
          'Course rosters created when nominations are approved, including assignment status and attendance readiness.',
      },
      {
        label: 'Attendance',
        to: '/attendance',
        icon: ClipboardList,
        permission: 'attendance:read',
        description:
          'Course attendance registers and participation records.',
      },
      {
        label: 'Feedback',
        to: '/feedback',
        icon: MessageSquareText,
        permission: 'feedback:read',
        description:
          'Course evaluations, participant feedback, and training outcomes.',
      },
    ],
  },
  {
    label: 'Oversight',
    items: [
      {
        label: 'Reports',
        to: '/reports',
        icon: BarChart3,
        permission: 'reports:read',
        description:
          'Management reporting, statutory returns, and controlled exports.',
      },
      {
        label: 'Notifications',
        to: '/notifications',
        icon: Bell,
        permission: 'notifications:read',
        description:
          'Workflow alerts, approvals, and system announcements.',
      },
    ],
  },
  {
    label: 'System',
    items: [
      {
        label: 'System Activity',
        to: '/system-activity',
        icon: ScrollText,
        permission: 'audit:read',
        description:
          'Immutable audit trail of promotions, overrides, and account changes.',
      },
      {
        label: 'Administration',
        to: '/administration',
        icon: ShieldCheck,
        permission: 'users:read',
        description:
          'User accounts, role assignments, permissions, and audit trail.',
      },
      {
        label: 'Settings',
        to: '/settings',
        icon: Settings,
        permission: 'settings:read',
        description:
          'System configuration, organizational parameters, and integrations.',
      },
    ],
  },
]

export const NAV_ITEMS: NavItem[] = NAV_SECTIONS.flatMap((section) => section.items)

export function findNavItem(pathname: string): NavItem | undefined {
  if (pathname === '/') {
    return NAV_ITEMS.find((item) => item.to === '/')
  }
  return NAV_ITEMS.find((item) => item.to !== '/' && pathname.startsWith(item.to))
}

export function findNavSection(pathname: string): NavSection | undefined {
  return NAV_SECTIONS.find((section) =>
    section.items.some((item) =>
      item.to === '/' ? pathname === '/' : pathname.startsWith(item.to),
    ),
  )
}

export function visibleNavSections(permissions: readonly string[]): NavSection[] {
  const granted = new Set(permissions)
  return NAV_SECTIONS.map((section) => ({
    ...section,
    items: section.items.filter((item) => granted.has(item.permission)),
  })).filter((section) => section.items.length > 0)
}
