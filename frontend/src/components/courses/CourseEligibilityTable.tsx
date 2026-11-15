import {
  AlertCircle,
  BadgeCheck,
  ChevronRight,
  ClipboardCheck,
  Settings2,
} from 'lucide-react'

import { CourseStatusBadge } from '@/components/courses/CourseStatusBadge'
import { formatServiceDate } from '@/lib/format'
import type { CourseSummary } from '@/types/courses'

interface CourseEligibilityTableProps {
  courses: CourseSummary[]
  loading?: boolean
  canManage: boolean
  onConfigure: (course: CourseSummary) => void
  onView: (course: CourseSummary) => void
}

function TableSkeleton() {
  return (
    <div className="space-y-3 p-5" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-center gap-4">
          <div className="flex-1 space-y-2">
            <div className="h-3 w-2/5 animate-pulse rounded bg-cream-100" />
            <div className="h-2.5 w-1/4 animate-pulse rounded bg-cream-100" />
          </div>
          <div className="h-5 w-20 animate-pulse rounded-full bg-cream-100" />
          <div className="hidden h-6 w-48 animate-pulse rounded-lg bg-cream-100 md:block" />
          <div className="h-8 w-24 animate-pulse rounded-lg bg-cream-100" />
        </div>
      ))}
    </div>
  )
}

function CriterionMark({
  label,
  count,
}: {
  label: string
  count: number
}) {
  const met = count > 0
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] ring-1 ${
        met
          ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
          : 'bg-amber-50 text-amber-700 ring-amber-200'
      }`}
    >
      {met ? (
        <BadgeCheck className="h-3 w-3" aria-hidden="true" />
      ) : (
        <AlertCircle className="h-3 w-3" aria-hidden="true" />
      )}
      {label} {count > 0 ? count : ''}
    </span>
  )
}

export function CourseEligibilityTable({
  courses,
  loading = false,
  canManage,
  onConfigure,
  onView,
}: CourseEligibilityTableProps) {
  if (loading) {
    return (
      <div role="status" aria-label="Loading eligibility configuration">
        <TableSkeleton />
        <span className="sr-only">Loading eligibility configuration…</span>
      </div>
    )
  }

  return (
    <>
      <div className="hidden overflow-x-auto lg:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-cream-200 bg-cream-50/70 text-[10px] uppercase tracking-[0.12em] text-ink-500">
              <th scope="col" className="px-5 py-3 font-semibold">
                Course
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Status
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Mandatory criteria
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Thresholds
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Schedule
              </th>
              <th scope="col" className="px-2 py-3">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cream-200/80">
            {courses.map((course) => {
              const eligibility = course.eligibility
              const rankCount = eligibility?.eligible_ranks.length ?? 0
              const corpsCount = eligibility?.eligible_corps.length ?? 0
              const prerequisiteCount = eligibility?.prerequisites.length ?? 0

              return (
                <tr
                  key={course.id}
                  className="transition-colors hover:bg-cream-50/70"
                >
                  <td className="px-5 py-3.5">
                    <p className="max-w-[22rem] truncate text-[13px] font-semibold text-forest-900">
                      {course.title}
                    </p>
                    <p className="mt-0.5 text-[11px] text-ink-500">
                      <span className="font-mono uppercase tracking-tight">
                        {course.code}
                      </span>
                      {' · '}
                      {course.category.code}
                    </p>
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5">
                    <CourseStatusBadge status={course.status} />
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex flex-wrap gap-1">
                      <CriterionMark label="Ranks" count={rankCount} />
                      <CriterionMark label="Corps" count={corpsCount} />
                      <CriterionMark
                        label="Prereqs"
                        count={prerequisiteCount}
                      />
                    </div>
                    {!course.eligibility_complete ? (
                      <p className="mt-1 text-[10px] text-amber-800">
                        Missing: {course.eligibility_gaps.join(', ')}
                      </p>
                    ) : null}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-[11px] text-ink-600">
                    {eligibility ? (
                      <>
                        <p>{eligibility.min_time_in_rank_months} months in rank</p>
                        <p>{eligibility.min_years_of_service} years service</p>
                      </>
                    ) : (
                      <p className="text-amber-800">Not configured</p>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-[11px] text-ink-600">
                    {course.start_date || course.end_date
                      ? `${formatServiceDate(course.start_date, 'TBC')} – ${formatServiceDate(course.end_date, 'TBC')}`
                      : 'Not scheduled'}
                  </td>
                  <td className="px-2 py-3.5">
                    <div className="flex items-center justify-end gap-1">
                      <button
                        type="button"
                        onClick={() => onView(course)}
                        aria-label={`View ${course.title}`}
                        className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800"
                      >
                        <ChevronRight className="h-4 w-4" aria-hidden="true" />
                      </button>
                      {canManage && course.status !== 'archived' ? (
                        <button
                          type="button"
                          onClick={() => onConfigure(course)}
                          className="inline-flex items-center gap-1 rounded-lg border border-cream-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-forest-800 transition-colors hover:border-gold-400 hover:text-gold-700"
                        >
                          <Settings2 className="h-3.5 w-3.5" aria-hidden="true" />
                          Configure
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <ul className="divide-y divide-cream-200 lg:hidden">
        {courses.map((course) => {
          const eligibility = course.eligibility
          return (
            <li key={course.id} className="px-4 py-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-forest-900">
                    {course.title}
                  </p>
                  <p className="mt-0.5 font-mono text-[10px] uppercase tracking-wide text-ink-500">
                    {course.code} · {course.category.code}
                  </p>
                </div>
                <CourseStatusBadge status={course.status} />
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                <CriterionMark
                  label="Ranks"
                  count={eligibility?.eligible_ranks.length ?? 0}
                />
                <CriterionMark
                  label="Corps"
                  count={eligibility?.eligible_corps.length ?? 0}
                />
                <CriterionMark
                  label="Prereqs"
                  count={eligibility?.prerequisites.length ?? 0}
                />
              </div>
              {eligibility ? (
                <p className="mt-2 text-[11px] text-ink-600">
                  {eligibility.min_time_in_rank_months} months in rank ·{' '}
                  {eligibility.min_years_of_service} years service
                </p>
              ) : (
                <p className="mt-2 text-[11px] text-amber-800">
                  No eligibility configuration.
                </p>
              )}
              <div className="mt-3 flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => onView(course)}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  <ClipboardCheck
                    className="h-3.5 w-3.5"
                    aria-hidden="true"
                  />
                  View
                </button>
                {canManage && course.status !== 'archived' ? (
                  <button
                    type="button"
                    onClick={() => onConfigure(course)}
                    className="ocms-btn-primary px-3 py-1.5 text-xs"
                  >
                    <Settings2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Configure
                  </button>
                ) : null}
              </div>
            </li>
          )
        })}
      </ul>
    </>
  )
}
