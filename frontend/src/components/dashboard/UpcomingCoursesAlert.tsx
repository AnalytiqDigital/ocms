import { Link } from 'react-router-dom'
import {
  AlertCircle,
  ArrowRight,
  CalendarClock,
  RefreshCw,
  UserRoundCheck,
} from 'lucide-react'

import { COURSE_STATUS_LABELS, COURSE_STATUS_TONES } from '@/lib/courses'
import { formatServiceDate } from '@/lib/format'
import type { DashboardSummary } from '@/types/dashboard'

interface UpcomingCoursesAlertProps {
  summary: DashboardSummary | null
  loading: boolean
  error: string | null
  onRetry: () => void
}

function Counter({
  label,
  value,
  description,
}: {
  label: string
  value: number
  description: string
}) {
  return (
    <div className="rounded-xl border border-cream-200 bg-white px-4 py-3.5">
      <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
        {label}
      </p>
      <p className="mt-1.5 font-display text-4xl font-semibold leading-none text-forest-900">
        {value}
      </p>
      <p className="mt-1.5 text-[11px] leading-4 text-ink-500">{description}</p>
    </div>
  )
}

export function UpcomingCoursesAlert({
  summary,
  loading,
  error,
  onRetry,
}: UpcomingCoursesAlertProps) {
  return (
    <section
      className="ocms-card overflow-hidden border-forest-700/20"
      aria-labelledby="upcoming-alert"
    >
      <header className="flex flex-wrap items-center justify-between gap-3 bg-forest-900 px-5 py-4 text-cream-50">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-gold-400">
            Command alert
          </p>
          <h2
            id="upcoming-alert"
            className="mt-1 font-display text-xl font-semibold tracking-tight"
          >
            Upcoming courses &amp; eligible officers
          </h2>
          {summary ? (
            <p className="mt-1 text-[11px] text-cream-100/75">
              Rolling {summary.window_days}-day window · {formatServiceDate(summary.as_of)}{' '}
              to {formatServiceDate(summary.window_end)}
            </p>
          ) : null}
        </div>
        <Link
          to="/course-eligibility?tab=screening"
          className="inline-flex items-center gap-1.5 rounded-lg border border-cream-200/25 px-3 py-1.5 text-xs font-semibold text-cream-100 transition-colors hover:border-gold-400 hover:text-gold-300"
        >
          Open screening
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </header>

      {error ? (
        <div className="flex items-start justify-between gap-3 px-5 py-6" role="alert">
          <div className="flex items-start gap-2.5">
            <AlertCircle
              className="mt-0.5 h-4 w-4 shrink-0 text-red-600"
              aria-hidden="true"
            />
            <div>
              <p className="text-sm font-semibold text-forest-900">
                Alert counters unavailable
              </p>
              <p className="mt-1 text-xs leading-5 text-ink-600">{error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="ocms-btn-secondary px-3 py-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry
          </button>
        </div>
      ) : loading && summary === null ? (
        <div className="grid gap-4 p-5 sm:grid-cols-2" aria-hidden="true">
          {[0, 1].map((slot) => (
            <div key={slot} className="h-24 animate-pulse rounded-xl bg-cream-100" />
          ))}
        </div>
      ) : summary ? (
        <div className="grid gap-5 p-5 lg:grid-cols-[minmax(0,17rem)_minmax(0,1fr)]">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
            <Counter
              label="Upcoming courses"
              value={summary.upcoming_courses}
              description={`Courses starting in the next ${summary.window_days} days.`}
            />
            <Counter
              label="Eligible officers"
              value={summary.eligible_officers}
              description={`Distinct active officers across ${summary.eligible_assignments} eligible course placement${
                summary.eligible_assignments === 1 ? '' : 's'
              }.`}
            />
          </div>

          <div>
            <div className="flex items-baseline justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-ink-500">
                Courses starting within {summary.window_days} days
              </h3>
              <p className="text-[10px] text-ink-500">
                As at {formatServiceDate(summary.as_of)}
              </p>
            </div>
            {summary.upcoming.length === 0 ? (
              <p className="mt-3 rounded-lg border border-cream-200 bg-cream-50/70 px-4 py-4 text-xs leading-5 text-ink-600">
                No course starts within the next {summary.window_days} days.
                Publish and schedule a course to surface it here.
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-cream-200 overflow-hidden rounded-lg border border-cream-200">
                {summary.upcoming.map((course) => (
                  <li
                    key={course.course_id}
                    className="flex flex-wrap items-center gap-3 bg-white px-4 py-2.5"
                  >
                    <CalendarClock
                      className="h-4 w-4 shrink-0 text-gold-600"
                      aria-hidden="true"
                    />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[13px] font-semibold text-forest-900">
                        {course.code} · {course.title}
                      </p>
                      <p className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-ink-500">
                        <span>Starts {formatServiceDate(course.start_date)}</span>
                        <span
                          className={`inline-flex items-center rounded-full px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.06em] ring-1 ring-inset ${
                            COURSE_STATUS_TONES[course.status]
                          }`}
                        >
                          {COURSE_STATUS_LABELS[course.status]}
                        </span>
                      </p>
                    </div>
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-forest-800">
                      <UserRoundCheck
                        className="h-3.5 w-3.5 text-forest-600"
                        aria-hidden="true"
                      />
                      {course.eligible_officers} eligible
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      ) : null}
    </section>
  )
}
