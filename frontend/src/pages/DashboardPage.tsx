import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import {
  CalendarDays,
  ClipboardList,
  GraduationCap,
  LockKeyhole,
  ShieldCheck,
  UserRoundCheck,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { UpcomingCoursesAlert } from '@/components/dashboard/UpcomingCoursesAlert'
import { useAuth } from '@/context/AuthContext'
import { dashboardApi } from '@/lib/dashboard'
import { formatDateTime, formatLongDate } from '@/lib/format'
import { getDisplayName, getRoleSummary } from '@/lib/user'
import type { DashboardSummary } from '@/types/dashboard'

interface MetricSlot {
  label: string
  description: string
  icon: LucideIcon
}

const METRIC_SLOTS: readonly MetricSlot[] = [
  {
    label: 'Total Officers',
    description: 'Registered officer records',
    icon: UsersRound,
  },
  {
    label: 'Active Courses',
    description: 'Courses currently in delivery',
    icon: GraduationCap,
  },
  {
    label: 'Pending Nominations',
    description: 'Awaiting screening or approval',
    icon: UserRoundCheck,
  },
  {
    label: 'Attendance Rate',
    description: 'Current course average',
    icon: ClipboardList,
  },
]

interface DetailRowProps {
  label: string
  children: ReactNode
}

function DetailRow({ label, children }: DetailRowProps) {
  return (
    <div className="flex items-start justify-between gap-4 px-5 py-3.5">
      <dt className="text-xs text-ink-500">{label}</dt>
      <dd className="max-w-[62%] text-right text-xs font-medium text-forest-900">
        {children}
      </dd>
    </div>
  )
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export function DashboardPage() {
  const { user } = useAuth()
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [summaryLoading, setSummaryLoading] = useState(true)
  const [summaryError, setSummaryError] = useState<string | null>(null)
  const [summaryAttempt, setSummaryAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setSummaryLoading(true)
    setSummaryError(null)
    dashboardApi
      .summary(controller.signal)
      .then((data) => {
        setSummary(data)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setSummaryError(
          requestError instanceof Error
            ? requestError.message
            : 'The dashboard counters could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setSummaryLoading(false)
        }
      })
    return () => controller.abort()
  }, [summaryAttempt])

  const retrySummary = useCallback(() => {
    setSummaryAttempt((attempt) => attempt + 1)
  }, [])

  if (user === null) {
    return null
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Command overview"
        title="Dashboard"
        description={`Welcome, ${getDisplayName(user)}. Live officer training metrics, upcoming courses, and nomination activity across the command.`}
        actions={
          <div className="inline-flex w-fit items-center gap-2 rounded-lg border border-cream-200 bg-white px-3 py-2 text-xs font-medium text-ink-600">
            <CalendarDays className="h-4 w-4 text-gold-600" aria-hidden="true" />
            <time dateTime={new Date().toISOString()}>{formatLongDate()}</time>
          </div>
        }
      />

      <UpcomingCoursesAlert
        summary={summary}
        loading={summaryLoading}
        error={summaryError}
        onRetry={retrySummary}
      />

      <section aria-labelledby="key-indicators">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
          <h2
            id="key-indicators"
            className="text-sm font-semibold text-forest-900"
          >
            Key indicators
          </h2>
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-ink-500">
            Live data pending module activation
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {METRIC_SLOTS.map(({ label, description, icon: Icon }) => {
            const value =
              label === 'Total Officers' && summary
                ? summary.total_officers
                : null
            return (
              <article key={label} className="ocms-card p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-medium text-ink-600">{label}</p>
                    <p
                      className={`mt-2 font-display text-4xl font-semibold leading-none ${
                        value === null
                          ? 'text-forest-900/30'
                          : 'text-forest-900'
                      }`}
                      aria-label={
                        value === null
                          ? `${label}: no data available`
                          : `${label}: ${value}`
                      }
                    >
                      {value ?? '—'}
                    </p>
                    <p className="mt-2 text-[11px] leading-4 text-ink-500">
                      {description}
                    </p>
                  </div>
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-forest-800 text-gold-400">
                    <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
                  </div>
                </div>
                <div className="mt-4 border-t border-cream-200 pt-3">
                  <span className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        value === null ? 'bg-military-400' : 'bg-emerald-500'
                      }`}
                      aria-hidden="true"
                    />
                    {value === null ? 'Awaiting data source' : 'Live database'}
                  </span>
                </div>
              </article>
            )
          })}
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-3">
        <section
          className="ocms-card overflow-hidden lg:col-span-2"
          aria-labelledby="course-pipeline"
        >
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 px-5 py-4">
            <div>
              <h2
                id="course-pipeline"
                className="text-sm font-semibold text-forest-900"
              >
                Course pipeline
              </h2>
              <p className="mt-0.5 text-xs text-ink-500">
                Courses by phase, capacity, and delivery status
              </p>
            </div>
            <Link
              to="/courses"
              className="text-xs font-semibold text-forest-700 transition-colors hover:text-gold-600"
            >
              Open courses
            </Link>
          </header>
          <EmptyState
            icon={GraduationCap}
            title="No course records available"
            description="This panel will display live course allocations and delivery progress once the Courses module is connected."
            action={
              <Link to="/courses" className="ocms-btn-secondary">
                View course workspace
              </Link>
            }
          />
        </section>

        <aside
          className="ocms-card overflow-hidden"
          aria-labelledby="session-access"
        >
          <header className="flex items-center justify-between gap-2 border-b border-cream-200 px-5 py-4">
            <div>
              <h2
                id="session-access"
                className="text-sm font-semibold text-forest-900"
              >
                Session &amp; access
              </h2>
              <p className="mt-0.5 text-xs text-ink-500">
                Your current authenticated profile
              </p>
            </div>
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cream-100 text-forest-700">
              <ShieldCheck className="h-[18px] w-[18px]" aria-hidden="true" />
            </div>
          </header>

          <dl className="divide-y divide-cream-200">
            <DetailRow label="Officer">{getDisplayName(user)}</DetailRow>
            <DetailRow label="Role">{getRoleSummary(user)}</DetailRow>
            <DetailRow label="Permissions">
              {user.permissions.length} granted
            </DetailRow>
            <DetailRow label="Last sign-in">
              {formatDateTime(user.last_login_at)}
            </DetailRow>
            <DetailRow label="Account">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-emerald-700">
                <span
                  className="h-1.5 w-1.5 rounded-full bg-emerald-500"
                  aria-hidden="true"
                />
                {user.is_active ? 'Active' : 'Inactive'}
              </span>
            </DetailRow>
          </dl>

          <p className="flex items-start gap-2 border-t border-cream-200 bg-cream-50/60 px-5 py-3 text-[11px] leading-4 text-ink-500">
            <LockKeyhole
              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-600"
              aria-hidden="true"
            />
            Session secured with a short-lived token in an HttpOnly cookie.
          </p>
        </aside>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <section
          className="ocms-card overflow-hidden lg:col-span-2"
          aria-labelledby="nominations-queue"
        >
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 px-5 py-4">
            <div>
              <h2
                id="nominations-queue"
                className="text-sm font-semibold text-forest-900"
              >
                Nominations queue
              </h2>
              <p className="mt-0.5 text-xs text-ink-500">
                Nominations requiring screening or command approval
              </p>
            </div>
            <Link
              to="/nominations"
              className="text-xs font-semibold text-forest-700 transition-colors hover:text-gold-600"
            >
              Review queue
            </Link>
          </header>
          <EmptyState
            compact
            icon={UserRoundCheck}
            title="Nominations not connected"
            description="No nomination data source is connected yet. Live workflow items will appear here for authorised reviewers."
          />
        </section>

        <section
          className="ocms-card overflow-hidden"
          aria-labelledby="recent-notifications"
        >
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 px-5 py-4">
            <div>
              <h2
                id="recent-notifications"
                className="text-sm font-semibold text-forest-900"
              >
                Notifications
              </h2>
              <p className="mt-0.5 text-xs text-ink-500">
                Workflow and system alerts
              </p>
            </div>
          </header>
          <EmptyState
            compact
            icon={ClipboardList}
            title="Alerts not connected"
            description="Approval requests and system notices will be listed here."
          />
        </section>
      </div>
    </div>
  )
}
