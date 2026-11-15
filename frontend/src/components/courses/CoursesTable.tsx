import {
  AlertCircle,
  BadgeCheck,
  CalendarDays,
  ChevronRight,
  Layers,
  UsersRound,
} from 'lucide-react'

import { CourseStatusBadge } from '@/components/courses/CourseStatusBadge'
import { formatServiceDate } from '@/lib/format'
import type { CourseSummary } from '@/types/courses'

interface CoursesTableProps {
  courses: CourseSummary[]
  loading?: boolean
  onOpen: (course: CourseSummary) => void
}

function TableSkeleton() {
  return (
    <div className="space-y-3 p-5" aria-hidden="true">
      {[0, 1, 2, 3, 4, 5].map((row) => (
        <div key={row} className="flex items-center gap-4">
          <div className="h-9 w-9 animate-pulse rounded-lg bg-cream-100" />
          <div className="flex-1 space-y-2">
            <div className="h-3 w-2/5 animate-pulse rounded bg-cream-100" />
            <div className="h-2.5 w-1/4 animate-pulse rounded bg-cream-100" />
          </div>
          <div className="hidden h-5 w-20 animate-pulse rounded-full bg-cream-100 sm:block" />
          <div className="hidden h-3 w-24 animate-pulse rounded bg-cream-100 md:block" />
          <div className="h-5 w-16 animate-pulse rounded-full bg-cream-100" />
        </div>
      ))}
    </div>
  )
}

function EligibilityIndicator({ course }: { course: CourseSummary }) {
  if (course.eligibility_complete) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-emerald-700 ring-1 ring-emerald-200">
        <BadgeCheck className="h-3 w-3" aria-hidden="true" />
        Complete
      </span>
    )
  }

  return (
    <span
      className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-amber-700 ring-1 ring-amber-200"
      title={course.eligibility_gaps.join(', ')}
    >
      <AlertCircle className="h-3 w-3" aria-hidden="true" />
      {course.eligibility_gaps.length} gap
      {course.eligibility_gaps.length === 1 ? '' : 's'}
    </span>
  )
}

function scheduleLabel(course: CourseSummary): string {
  if (!course.start_date && !course.end_date) {
    return 'Not scheduled'
  }
  const start = formatServiceDate(course.start_date, 'TBC')
  const end = formatServiceDate(course.end_date, 'TBC')
  return `${start} – ${end}`
}

export function CoursesTable({
  courses,
  loading = false,
  onOpen,
}: CoursesTableProps) {
  if (loading) {
    return (
      <div role="status" aria-label="Loading courses">
        <TableSkeleton />
        <span className="sr-only">Loading courses…</span>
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
              <th scope="col" className="px-5 py-3 font-semibold">
                Category
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Status
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Schedule
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Slots
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Eligibility
              </th>
              <th scope="col" className="px-2 py-3">
                <span className="sr-only">Open course</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cream-200/80">
            {courses.map((course) => (
              <tr
                key={course.id}
                className="transition-colors hover:bg-cream-50/70"
              >
                <td className="px-5 py-3.5">
                  <div className="flex items-start gap-3">
                    <span
                      className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-gold-500/40 bg-gold-500/15"
                      aria-hidden="true"
                    >
                      <Layers className="h-4 w-4 text-forest-800" />
                    </span>
                    <button
                      type="button"
                      onClick={() => onOpen(course)}
                      className="group min-w-0 text-left"
                    >
                      <span className="block max-w-[22rem] truncate text-[13px] font-semibold text-forest-900 transition-colors group-hover:text-gold-600">
                        {course.title}
                      </span>
                      <span className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-ink-500">
                        <span className="font-mono uppercase tracking-tight">
                          {course.code}
                        </span>
                        {course.legacy_number !== null ? (
                          <span>Legacy #{course.legacy_number}</span>
                        ) : null}
                      </span>
                    </button>
                  </div>
                </td>
                <td className="px-5 py-3.5">
                  <p className="text-xs font-semibold text-forest-900">
                    {course.category.code}
                  </p>
                  <p className="max-w-[12rem] truncate text-[11px] text-ink-500">
                    {course.category.name}
                  </p>
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <CourseStatusBadge status={course.status} />
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <p className="flex items-center gap-1.5 text-xs font-medium text-forest-900">
                    <CalendarDays
                      className="h-3.5 w-3.5 text-ink-500"
                      aria-hidden="true"
                    />
                    {scheduleLabel(course)}
                  </p>
                  <p className="mt-0.5 text-[11px] text-ink-500">
                    {course.nomination_close_date
                      ? `Nominations close ${formatServiceDate(course.nomination_close_date)}`
                      : 'No nomination window'}
                  </p>
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-forest-900">
                    <UsersRound
                      className="h-3.5 w-3.5 text-ink-500"
                      aria-hidden="true"
                    />
                    {course.slots ?? '—'}
                  </p>
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <EligibilityIndicator course={course} />
                </td>
                <td className="px-2 py-3.5">
                  <button
                    type="button"
                    onClick={() => onOpen(course)}
                    aria-label={`Open ${course.title}`}
                    className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800"
                  >
                    <ChevronRight className="h-4 w-4" aria-hidden="true" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="divide-y divide-cream-200 lg:hidden">
        {courses.map((course) => (
          <li key={course.id}>
            <button
              type="button"
              onClick={() => onOpen(course)}
              className="flex w-full items-start gap-3 px-4 py-4 text-left transition-colors hover:bg-cream-50/70"
            >
              <span
                className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-gold-500/40 bg-gold-500/15"
                aria-hidden="true"
              >
                <Layers className="h-4 w-4 text-forest-800" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-start justify-between gap-2">
                  <span className="truncate text-sm font-semibold text-forest-900">
                    {course.title}
                  </span>
                  <CourseStatusBadge status={course.status} />
                </span>
                <span className="mt-0.5 block font-mono text-[10px] uppercase tracking-wide text-ink-500">
                  {course.code}
                  {course.legacy_number !== null
                    ? ` · Legacy #${course.legacy_number}`
                    : ''}
                </span>
                <span className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-ink-600">
                  <span>{course.category.code}</span>
                  <span aria-hidden="true">·</span>
                  <span>{scheduleLabel(course)}</span>
                  <span aria-hidden="true">·</span>
                  <span>{course.slots ?? '—'} slots</span>
                </span>
                <span className="mt-2 block">
                  <EligibilityIndicator course={course} />
                </span>
              </span>
              <ChevronRight
                className="mt-1 h-4 w-4 shrink-0 text-cream-300"
                aria-hidden="true"
              />
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}
