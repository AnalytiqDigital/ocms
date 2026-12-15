import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  BadgeCheck,
  CalendarCheck2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  RefreshCw,
  Search,
  UserMinus,
  UserRoundCheck,
  UsersRound,
  X,
  XCircle,
} from 'lucide-react'

import { AssignmentStatusBadge } from '@/components/assignments/AssignmentStatusBadge'
import { CancelAssignmentDialog } from '@/components/assignments/CancelAssignmentDialog'
import { EmptyState } from '@/components/EmptyState'
import { OverrideRemoveDialog } from '@/components/nominations/OverrideRemoveDialog'
import { PageHeader } from '@/components/PageHeader'
import { useAuth } from '@/context/AuthContext'
import { ApiError } from '@/lib/api'
import { assignmentApi } from '@/lib/assignments'
import { formatDateTime } from '@/lib/format'
import type { CourseBrief } from '@/types/courses'
import type {
  Assignment,
  AssignmentCourseOverview,
  AssignmentListResponse,
  AssignmentStatus,
} from '@/types/workflow'

interface RemovalTarget {
  course: CourseBrief
  officerId: string
  officerName: string
}

interface CancellationTarget {
  assignmentId: string
  course: CourseBrief
  officerName: string
}

const PAGE_SIZE = 20
const STATUS_VALUES: AssignmentStatus[] = [
  'assigned',
  'completed',
  'cancelled',
]

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message
  }
  return error instanceof Error ? error.message : fallback
}

export function CourseAssignmentsPage() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const courseId = searchParams.get('course') ?? ''
  const statusParam = searchParams.get('status') ?? ''
  const status: AssignmentStatus | '' = STATUS_VALUES.includes(
    statusParam as AssignmentStatus,
  )
    ? (statusParam as AssignmentStatus)
    : ''
  const q = searchParams.get('q') ?? ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [overview, setOverview] = useState<AssignmentCourseOverview[] | null>(
    null,
  )
  const [overviewLoading, setOverviewLoading] = useState(true)
  const [overviewError, setOverviewError] = useState<string | null>(null)
  const [overviewAttempt, setOverviewAttempt] = useState(0)

  const [data, setData] = useState<AssignmentListResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  const [searchInput, setSearchInput] = useState(q)
  const [notice, setNotice] = useState<string | null>(null)
  const [removal, setRemoval] = useState<RemovalTarget | null>(null)
  const [cancellation, setCancellation] = useState<CancellationTarget | null>(
    null,
  )

  const canOverride =
    user?.permissions.includes('nominations:approve') ?? false
  const canManage =
    user?.permissions.includes('assignments:manage') ?? false

  const updateParams = useCallback(
    (patch: Record<string, string | null>, keepPage = false) => {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current)
          for (const [key, value] of Object.entries(patch)) {
            if (value === null || value === '') {
              next.delete(key)
            } else {
              next.set(key, value)
            }
          }
          if (!keepPage) {
            next.delete('page')
          }
          return next
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  useEffect(() => {
    const controller = new AbortController()
    setOverviewLoading(true)
    setOverviewError(null)
    assignmentApi
      .courses(controller.signal)
      .then((response) => {
        setOverview(response)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setOverviewError(
          errorMessage(
            requestError,
            'The assignment roster index could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setOverviewLoading(false)
        }
      })
    return () => controller.abort()
  }, [overviewAttempt])

  useEffect(() => {
    if (!overview || overview.length === 0) {
      return
    }
    if (courseId && overview.some((entry) => entry.course.id === courseId)) {
      return
    }
    updateParams({ course: overview[0]?.course.id ?? null }, true)
  }, [overview, courseId, updateParams])

  useEffect(() => {
    setSearchInput(q)
  }, [q])

  useEffect(() => {
    const trimmed = searchInput.trim()
    if (trimmed === q) {
      return
    }
    const timer = window.setTimeout(() => {
      updateParams({ q: trimmed })
    }, 350)
    return () => window.clearTimeout(timer)
  }, [searchInput, q, updateParams])

  useEffect(() => {
    if (!courseId) {
      setData(null)
      setLoading(false)
      return
    }
    const controller = new AbortController()
    setLoading(true)
    setListError(null)
    assignmentApi
      .list(
        {
          course_id: courseId,
          status: status || undefined,
          q: q || undefined,
          page,
          page_size: PAGE_SIZE,
        },
        controller.signal,
      )
      .then((response) => {
        if (response.pages > 0 && page > response.pages) {
          updateParams({ page: String(response.pages) }, true)
          return
        }
        setData(response)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setListError(
          errorMessage(requestError, 'The course roster could not be loaded.'),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [courseId, status, q, page, refreshToken, updateParams])

  const selectedCourse =
    overview?.find((entry) => entry.course.id === courseId) ?? null

  const summary = data?.summary ?? {
    total: 0,
    assigned: 0,
    completed: 0,
    cancelled: 0,
  }

  const summaryCards = useMemo(
    () => [
      {
        key: '' as const,
        label: 'On roster',
        value: summary.total,
        icon: UsersRound,
        tone: 'text-forest-700',
        activeTone: 'text-forest-900',
      },
      {
        key: 'assigned' as const,
        label: 'Assigned',
        value: summary.assigned,
        icon: UserRoundCheck,
        tone: 'text-sky-700',
        activeTone: 'text-sky-800',
      },
      {
        key: 'completed' as const,
        label: 'Completed',
        value: summary.completed,
        icon: CheckCircle2,
        tone: 'text-emerald-700',
        activeTone: 'text-emerald-800',
      },
      {
        key: 'cancelled' as const,
        label: 'Cancelled',
        value: summary.cancelled,
        icon: XCircle,
        tone: 'text-red-700',
        activeTone: 'text-red-800',
      },
    ],
    [summary],
  )

  const firstRow =
    data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0
  const activeFilters = Boolean(q.trim() || status)

  function goToPage(nextPage: number) {
    updateParams(
      nextPage <= 1 ? { page: null } : { page: String(nextPage) },
      true,
    )
  }

  function handleCourseChange(nextCourseId: string) {
    setData(null)
    setSearchInput('')
    updateParams({ course: nextCourseId, status: null, q: null })
  }

  function handleStatusChange(next: AssignmentStatus | '') {
    updateParams({ status: next || null })
  }

  function clearFilters() {
    setSearchInput('')
    updateParams({ status: null, q: null })
  }

  function handleRemoved() {
    setRemoval(null)
    setNotice('Manual override recorded: the officer was removed from the roster.')
    setOverviewAttempt((attempt) => attempt + 1)
    setRefreshToken((token) => token + 1)
  }

  function handleCancelled(assignment: Assignment) {
    setCancellation(null)
    setNotice(
      `${assignment.officer.full_name} was cancelled from ${assignment.course.code}. The slot is open for another nomination.`,
    )
    setOverviewAttempt((attempt) => attempt + 1)
    setRefreshToken((token) => token + 1)
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Training operations"
        title="Course assignments"
        description="Final course rosters generated automatically when a nomination is approved. Capacity, assignment authority, and timestamps are recorded against every officer."
        actions={
          <Link
            to="/nominations"
            className="ocms-btn-secondary inline-flex items-center gap-2"
          >
            <ClipboardList className="h-4 w-4" aria-hidden="true" />
            Nomination register
          </Link>
        }
      />

      {notice ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs leading-5 text-emerald-900"
        >
          <BadgeCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>{notice}</p>
        </div>
      ) : null}

      {overviewError ? (
        <div className="ocms-card px-5 py-10 text-center" role="alert">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="mt-4 text-sm font-semibold text-forest-900">
            Unable to load course rosters
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
            {overviewError}
          </p>
          <button
            type="button"
            onClick={() => setOverviewAttempt((attempt) => attempt + 1)}
            className="ocms-btn-secondary mt-4"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Retry
          </button>
        </div>
      ) : overviewLoading ? (
        <div
          className="ocms-card px-5 py-10 text-center text-sm text-ink-500"
          role="status"
        >
          Loading course rosters…
        </div>
      ) : !overview || overview.length === 0 ? (
        <div className="ocms-card">
          <EmptyState
            icon={CalendarCheck2}
            title="No course assignments yet"
            description="Course assignments are the approved officer rosters for each course. Review and approve a nomination first; approval creates the assignment and adds the officer to this roster automatically."
            action={
              <Link to="/nominations" className="ocms-btn-primary">
                <ClipboardList className="h-4 w-4" aria-hidden="true" />
                Open nominations & approvals
              </Link>
            }
          />
        </div>
      ) : (
        <>
          <section
            className="ocms-card p-4"
            aria-label="Roster course selection"
          >
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
              <div className="max-w-xl">
                <label htmlFor="assignment-course" className="ocms-label">
                  Course roster
                </label>
                <select
                  id="assignment-course"
                  value={courseId}
                  onChange={(event) => handleCourseChange(event.target.value)}
                  className="ocms-input"
                >
                  {overview.map((entry) => (
                    <option key={entry.course.id} value={entry.course.id}>
                      {entry.course.code} — {entry.course.title} (
                      {entry.summary.total} on roster)
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                {selectedCourse ? (
                  <p className="text-[11px] text-ink-500">
                    {selectedCourse.summary.assigned} assigned ·{' '}
                    {selectedCourse.summary.completed} completed ·{' '}
                    {selectedCourse.summary.cancelled} cancelled
                  </p>
                ) : null}
              </div>
            </div>
          </section>

          <section
            className="grid grid-cols-2 gap-2 sm:grid-cols-4"
            aria-label="Assignment summary"
          >
            {summaryCards.map((card) => {
              const Icon = card.icon
              const active = status === card.key
              return (
                <button
                  key={card.label}
                  type="button"
                  onClick={() => handleStatusChange(card.key)}
                  aria-pressed={active}
                  disabled={data === null}
                  className={`ocms-card flex flex-col gap-1 px-4 py-3 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                    active
                      ? 'border-forest-700 ring-2 ring-forest-700/15'
                      : 'hover:border-gold-400'
                  }`}
                >
                  <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                    <Icon
                      className={`h-3.5 w-3.5 ${active ? card.activeTone : card.tone}`}
                      aria-hidden="true"
                    />
                    {card.label}
                  </span>
                  <span className="text-2xl font-semibold leading-7 text-forest-900">
                    {card.value}
                  </span>
                </button>
              )
            })}
          </section>

          <section
            className="ocms-card overflow-hidden"
            aria-labelledby="assignment-roster"
          >
            <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
              <div>
                <h2
                  id="assignment-roster"
                  className="text-sm font-semibold text-forest-900"
                >
                  {selectedCourse
                    ? `${selectedCourse.course.code} roster`
                    : 'Course roster'}
                </h2>
                <p className="mt-0.5 text-xs text-ink-500">
                  {loading && data === null
                    ? 'Loading roster…'
                    : data
                      ? `${data.total} officer${data.total === 1 ? '' : 's'} in this view${
                          loading ? ' · updating…' : ''
                        }`
                      : 'Select a course roster.'}
                </p>
              </div>
              <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center">
                <div className="relative">
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-500"
                    aria-hidden="true"
                  />
                  <input
                    type="search"
                    value={searchInput}
                    onChange={(event) => setSearchInput(event.target.value)}
                    placeholder="Search officer or service number"
                    aria-label="Search the course roster"
                    className="ocms-input w-full py-2 pl-8 pr-8 text-xs sm:w-64"
                  />
                  {searchInput ? (
                    <button
                      type="button"
                      onClick={() => {
                        setSearchInput('')
                        updateParams({ q: null })
                      }}
                      aria-label="Clear roster search"
                      className="absolute right-2 top-1/2 flex h-5 w-5 -translate-y-1/2 items-center justify-center rounded text-ink-500 hover:text-forest-900"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  ) : null}
                </div>
                {activeFilters ? (
                  <button
                    type="button"
                    onClick={clearFilters}
                    className="ocms-btn-secondary px-3 py-1.5 text-xs"
                  >
                    Clear filters
                  </button>
                ) : null}
              </div>
            </header>

            {listError ? (
              <div className="px-5 py-10 text-center" role="alert">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
                  <AlertCircle className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-sm font-semibold text-forest-900">
                  Unable to load the roster
                </h3>
                <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
                  {listError}
                </p>
                <button
                  type="button"
                  onClick={() => setRefreshToken((token) => token + 1)}
                  className="ocms-btn-secondary mt-4"
                >
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  Retry
                </button>
              </div>
            ) : loading && data === null ? (
              <div className="px-5 py-10 text-center text-xs text-ink-500" role="status">
                Loading the roster…
              </div>
            ) : data === null ? (
              <EmptyState
                icon={CalendarCheck2}
                title="Select a course roster"
                description="Choose a course with approved assignments to see the final roster."
              />
            ) : data.items.length === 0 ? (
              <EmptyState
                icon={activeFilters ? Search : CalendarCheck2}
                title={activeFilters ? 'No officers match this view' : 'This roster is empty'}
                description={
                  activeFilters
                    ? 'Adjust the status filter or search term to widen the roster.'
                    : 'Approved nominations for this course will appear here automatically.'
                }
                action={
                  activeFilters ? (
                    <button
                      type="button"
                      onClick={clearFilters}
                      className="ocms-btn-secondary"
                    >
                      Clear filters
                    </button>
                  ) : undefined
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-cream-200 text-left text-xs">
                  <thead className="bg-cream-50/70 text-[10px] uppercase tracking-[0.1em] text-ink-500">
                    <tr>
                      <th scope="col" className="px-5 py-2.5 font-semibold">
                        #
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Officer
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Corps
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Status
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Assigned
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Authority
                      </th>
                      <th scope="col" className="px-5 py-2.5 font-semibold">
                        Source
                      </th>
                      {canOverride || canManage ? (
                        <th scope="col" className="px-5 py-2.5 font-semibold">
                          Actions
                        </th>
                      ) : null}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-cream-200 bg-white">
                    {data.items.map((assignment, index) => (
                      <tr key={assignment.id} className="hover:bg-cream-50/60">
                        <td className="px-5 py-3 text-ink-500">
                          {(data.page - 1) * data.page_size + index + 1}
                        </td>
                        <td className="px-3 py-3">
                          <p className="font-semibold text-forest-900">
                            {assignment.officer.rank.abbreviation}{' '}
                            {assignment.officer.full_name}
                          </p>
                          <p className="text-[11px] text-ink-500">
                            {assignment.officer.service_number}
                          </p>
                        </td>
                        <td className="px-3 py-3 text-ink-600">
                          {assignment.officer.corps.name}
                        </td>
                        <td className="px-3 py-3">
                          <AssignmentStatusBadge status={assignment.status} />
                        </td>
                        <td className="px-3 py-3 text-ink-600">
                          {formatDateTime(assignment.assigned_at)}
                        </td>
                        <td className="px-3 py-3 text-ink-600">
                          {assignment.assigned_by ?? 'Not recorded'}
                        </td>
                        <td className="px-5 py-3">
                          {assignment.nomination_id ? (
                            <Link
                              to={`/nominations?course=${assignment.course.id}`}
                              className="inline-flex items-center gap-1 text-[11px] font-semibold text-forest-800 hover:text-forest-900"
                            >
                              <UserRoundCheck
                                className="h-3.5 w-3.5"
                                aria-hidden="true"
                              />
                              Approved nomination
                            </Link>
                          ) : (
                            <span className="text-[11px] text-ink-500">
                              Direct assignment
                            </span>
                          )}
                        </td>
                        {canOverride || canManage ? (
                          <td className="px-5 py-3">
                            {assignment.status === 'assigned' ? (
                              <div className="flex flex-wrap items-center gap-1.5">
                                {canOverride && assignment.nomination_id ? (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setRemoval({
                                        course: assignment.course,
                                        officerId: assignment.officer.id,
                                        officerName: `${assignment.officer.rank.abbreviation} ${assignment.officer.full_name}`,
                                      })
                                    }
                                    className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-white px-2 py-1 text-[11px] font-semibold text-red-700 transition-colors hover:bg-red-50"
                                  >
                                    <UserMinus
                                      className="h-3 w-3"
                                      aria-hidden="true"
                                    />
                                    Remove
                                  </button>
                                ) : null}
                                {canManage ? (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      setCancellation({
                                        assignmentId: assignment.id,
                                        course: assignment.course,
                                        officerName: `${assignment.officer.rank.abbreviation} ${assignment.officer.full_name}`,
                                      })
                                    }
                                    className="inline-flex items-center gap-1 rounded-md border border-red-200 bg-white px-2 py-1 text-[11px] font-semibold text-red-700 transition-colors hover:bg-red-50"
                                  >
                                    <XCircle
                                      className="h-3 w-3"
                                      aria-hidden="true"
                                    />
                                    Cancel entry
                                  </button>
                                ) : null}
                              </div>
                            ) : (
                              <span className="text-[11px] text-ink-500">
                                —
                              </span>
                            )}
                          </td>
                        ) : null}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {data && data.pages > 1 ? (
              <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-cream-200 bg-cream-50/60 px-5 py-3">
                <p className="text-xs text-ink-500">
                  Showing {firstRow}–{lastRow} of {data.total} · Page {data.page}{' '}
                  of {data.pages}
                </p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => goToPage(page - 1)}
                    disabled={page <= 1}
                    className="ocms-btn-secondary px-3 py-1.5 text-xs"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                    Previous
                  </button>
                  <button
                    type="button"
                    onClick={() => goToPage(page + 1)}
                    disabled={page >= data.pages}
                    className="ocms-btn-secondary px-3 py-1.5 text-xs"
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              </footer>
            ) : null}
          </section>
        </>
      )}

      {removal ? (
        <OverrideRemoveDialog
          course={removal.course}
          officerId={removal.officerId}
          officerName={removal.officerName}
          onClose={() => setRemoval(null)}
          onRemoved={handleRemoved}
        />
      ) : null}

      {cancellation ? (
        <CancelAssignmentDialog
          assignmentId={cancellation.assignmentId}
          course={cancellation.course}
          officerName={cancellation.officerName}
          onClose={() => setCancellation(null)}
          onCancelled={handleCancelled}
        />
      ) : null}
    </div>
  )
}
