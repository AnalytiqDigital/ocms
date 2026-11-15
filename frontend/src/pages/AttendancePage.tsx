import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  Award,
  Check,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Clock,
  Copy,
  LoaderCircle,
  MessageSquareText,
  RefreshCw,
  RotateCcw,
  Search,
  UsersRound,
  X,
  XCircle,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import {
  AttendanceStatusBadge,
  CompletionStatusBadge,
  FeedbackRequestBadge,
  GradeBadge,
} from '@/components/assessment/AssessmentBadges'
import { GradeDialog } from '@/components/assessment/GradeDialog'
import { MarkAttendanceDialog } from '@/components/assessment/MarkAttendanceDialog'
import { useAuth } from '@/context/AuthContext'
import { ApiError } from '@/lib/api'
import {
  COMPLETION_STATUS_LABELS,
  attendanceApi,
  formatGradeScore,
  gradeIsRecordable,
  gradesApi,
} from '@/lib/assessment'
import { formatDateTime } from '@/lib/format'
import type {
  AttendanceCourseOverview,
  AttendanceListResponse,
  AttendanceRecord,
  AttendanceStatus,
  CompletionStatus,
  CourseGrade,
  FeedbackLink,
} from '@/types/assessment'

const PAGE_SIZE = 20
const GRADE_PAGE_SIZE = 100

const COMPLETION_VALUES: CompletionStatus[] = [
  'in_progress',
  'completed',
  'incomplete',
  'withdrawn',
]

const ATTENDANCE_VALUES: AttendanceStatus[] = [
  'pending',
  'present',
  'absent',
  'excused',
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

export function AttendancePage() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const canManageAttendance =
    user?.permissions.includes('attendance:manage') ?? false
  const canManageFeedback =
    user?.permissions.includes('feedback:manage') ?? false
  const canManageGrades = user?.permissions.includes('grades:manage') ?? false

  const courseId = searchParams.get('course') ?? ''
  const attendanceParam = searchParams.get('attendance') ?? ''
  const attendance: AttendanceStatus | '' = ATTENDANCE_VALUES.includes(
    attendanceParam as AttendanceStatus,
  )
    ? (attendanceParam as AttendanceStatus)
    : ''
  const completionParam = searchParams.get('completion') ?? ''
  const completion: CompletionStatus | '' = COMPLETION_VALUES.includes(
    completionParam as CompletionStatus,
  )
    ? (completionParam as CompletionStatus)
    : ''
  const q = searchParams.get('q') ?? ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [overview, setOverview] = useState<AttendanceCourseOverview[] | null>(
    null,
  )
  const [overviewLoading, setOverviewLoading] = useState(true)
  const [overviewError, setOverviewError] = useState<string | null>(null)
  const [overviewAttempt, setOverviewAttempt] = useState(0)

  const [data, setData] = useState<AttendanceListResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  const [grades, setGrades] = useState<Record<string, CourseGrade>>({})
  const [gradesError, setGradesError] = useState<string | null>(null)

  const [searchInput, setSearchInput] = useState(q)
  const [attendanceEditing, setAttendanceEditing] =
    useState<AttendanceRecord | null>(null)
  const [gradingRecord, setGradingRecord] = useState<AttendanceRecord | null>(
    null,
  )

  const [copiedId, setCopiedId] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [reissuingId, setReissuingId] = useState<string | null>(null)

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
    attendanceApi
      .courses(controller.signal)
      .then((response) => {
        setOverview(response)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setOverviewError(
          errorMessage(
            requestError,
            'The attendance register index could not be loaded.',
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
    attendanceApi
      .list(
        {
          course_id: courseId,
          attendance_status: attendance || undefined,
          completion_status: completion || undefined,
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
          errorMessage(
            requestError,
            'The attendance register could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [courseId, attendance, completion, q, page, refreshToken, updateParams])

  useEffect(() => {
    if (!courseId) {
      setGrades({})
      return
    }
    const controller = new AbortController()
    setGradesError(null)
    gradesApi
      .list(
        { course_id: courseId, page_size: GRADE_PAGE_SIZE },
        controller.signal,
      )
      .then((response) => {
        const next: Record<string, CourseGrade> = {}
        for (const grade of response.items) {
          next[grade.assignment_id] = grade
        }
        setGrades(next)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setGradesError(
          errorMessage(requestError, 'Verified grades could not be loaded.'),
        )
      })
    return () => controller.abort()
  }, [courseId])

  useEffect(() => {
    if (copiedId === null) {
      return
    }
    const timer = window.setTimeout(() => setCopiedId(null), 2500)
    return () => window.clearTimeout(timer)
  }, [copiedId])

  const selectedCourse =
    overview?.find((entry) => entry.course.id === courseId) ?? null

  const summary = data?.summary ?? {
    total: 0,
    pending: 0,
    present: 0,
    absent: 0,
    excused: 0,
    in_progress: 0,
    completed: 0,
    incomplete: 0,
    withdrawn: 0,
    feedback_pending: 0,
    feedback_submitted: 0,
  }

  const summaryCards = useMemo(
    () => [
      {
        key: '' as const,
        label: 'On register',
        value: summary.total,
        icon: UsersRound,
        tone: 'text-forest-700',
      },
      {
        key: 'present' as const,
        label: 'Present',
        value: summary.present,
        icon: Check,
        tone: 'text-emerald-700',
      },
      {
        key: 'absent' as const,
        label: 'Absent',
        value: summary.absent,
        icon: XCircle,
        tone: 'text-red-700',
      },
      {
        key: 'excused' as const,
        label: 'Excused',
        value: summary.excused,
        icon: Clock,
        tone: 'text-sky-700',
      },
    ],
    [
      summary.total,
      summary.present,
      summary.absent,
      summary.excused,
    ],
  )

  const firstRow =
    data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0
  const activeFilters = Boolean(q.trim() || attendance || completion)

  function goToPage(nextPage: number) {
    updateParams(
      nextPage <= 1 ? { page: null } : { page: String(nextPage) },
      true,
    )
  }

  function handleCourseChange(nextCourseId: string) {
    setData(null)
    setSearchInput('')
    setGrades({})
    updateParams({
      course: nextCourseId,
      attendance: null,
      completion: null,
      q: null,
    })
  }

  function handleAttendanceFilter(next: AttendanceStatus | '') {
    updateParams({ attendance: next || null })
  }

  function handleCompletionFilter(next: CompletionStatus | '') {
    updateParams({ completion: next || null })
  }

  function clearFilters() {
    setSearchInput('')
    updateParams({ attendance: null, completion: null, q: null })
  }

  function replaceRecord(updated: AttendanceRecord) {
    setData((current) =>
      current === null
        ? current
        : {
            ...current,
            items: current.items.map((item) =>
              item.id === updated.id ? updated : item,
            ),
          },
    )
    setRefreshToken((token) => token + 1)
  }

  function handleAttendanceSaved(updated: AttendanceRecord) {
    setAttendanceEditing(null)
    replaceRecord(updated)
  }

  function handleGradeSaved(saved: CourseGrade) {
    setGradingRecord(null)
    setGrades((current) => ({ ...current, [saved.assignment_id]: saved }))
    setRefreshToken((token) => token + 1)
  }

  async function handleCopy(record: AttendanceRecord, link: FeedbackLink) {
    if (!link.url) return
    setActionError(null)
    try {
      await navigator.clipboard.writeText(link.url)
      setCopiedId(record.id)
    } catch {
      setActionError(
        'The secure link could not be copied. Use the link text to copy it manually.',
      )
    }
  }

  async function handleReissue(record: AttendanceRecord) {
    setReissuingId(record.id)
    setActionError(null)
    try {
      const link = await attendanceApi.reissueLink(record.id)
      replaceRecord({ ...record, feedback: link })
    } catch (requestError) {
      setActionError(
        errorMessage(
          requestError,
          'The feedback link could not be reissued.',
        ),
      )
    } finally {
      setReissuingId(null)
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Training operations"
        title="Attendance register"
        description="Mark participation and completion for every officer on a course roster. Completing a course issues a secure, single-use feedback link and enables verified grading."
        actions={
          <Link
            to="/course-assignments"
            className="ocms-btn-secondary inline-flex items-center gap-2"
          >
            <UsersRound className="h-4 w-4" aria-hidden="true" />
            Course rosters
          </Link>
        }
      />

      {overviewError ? (
        <div className="ocms-card px-5 py-10 text-center" role="alert">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="mt-4 text-sm font-semibold text-forest-900">
            Unable to load attendance registers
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
          Loading attendance registers…
        </div>
      ) : !overview || overview.length === 0 ? (
        <div className="ocms-card">
          <EmptyState
            icon={ClipboardList}
            title="No attendance registers yet"
            description="Registers are provisioned automatically when an officer is assigned to an approved course."
            action={
              <Link to="/course-assignments" className="ocms-btn-primary">
                <UsersRound className="h-4 w-4" aria-hidden="true" />
                Open course rosters
              </Link>
            }
          />
        </div>
      ) : (
        <>
          <section
            className="ocms-card p-4"
            aria-label="Attendance course selection"
          >
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
              <div className="max-w-xl">
                <label htmlFor="attendance-course" className="ocms-label">
                  Course register
                </label>
                <select
                  id="attendance-course"
                  value={courseId}
                  onChange={(event) => handleCourseChange(event.target.value)}
                  className="ocms-input"
                >
                  {overview.map((entry) => (
                    <option key={entry.course.id} value={entry.course.id}>
                      {entry.course.code} — {entry.course.title} (
                      {entry.summary.total} on register)
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                {selectedCourse ? (
                  <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-ink-500">
                    <span>
                      {summary.completed} completed · {summary.feedback_pending}{' '}
                      feedback due
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <MessageSquareText
                        className="h-3.5 w-3.5"
                        aria-hidden="true"
                      />
                      {summary.feedback_submitted} submitted
                    </span>
                  </p>
                ) : null}
              </div>
            </div>
          </section>

          <section
            className="grid grid-cols-2 gap-2 sm:grid-cols-4"
            aria-label="Attendance summary"
          >
            {summaryCards.map((card) => {
              const Icon = card.icon
              const active = attendance === card.key
              return (
                <button
                  key={card.label}
                  type="button"
                  onClick={() => handleAttendanceFilter(card.key)}
                  aria-pressed={active}
                  disabled={data === null}
                  className={`ocms-card flex flex-col gap-1 px-4 py-3 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                    active
                      ? 'border-forest-700 ring-2 ring-forest-700/15'
                      : 'hover:border-gold-400'
                  }`}
                >
                  <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                    <Icon className={`h-3.5 w-3.5 ${card.tone}`} aria-hidden="true" />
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
            aria-labelledby="attendance-register"
          >
            <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
              <div>
                <h2
                  id="attendance-register"
                  className="text-sm font-semibold text-forest-900"
                >
                  {selectedCourse
                    ? `${selectedCourse.course.code} register`
                    : 'Course register'}
                </h2>
                <p className="mt-0.5 text-xs text-ink-500">
                  {loading && data === null
                    ? 'Loading register…'
                    : data
                      ? `${data.total} officer${data.total === 1 ? '' : 's'} in this view${
                          loading ? ' · updating…' : ''
                        }`
                      : 'Select a course register.'}
                </p>
              </div>
              <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center">
                <select
                  value={completion}
                  onChange={(event) =>
                    handleCompletionFilter(
                      event.target.value as CompletionStatus | '',
                    )
                  }
                  aria-label="Filter by completion status"
                  className="ocms-input py-2 text-xs sm:w-44"
                >
                  <option value="">All completion states</option>
                  {COMPLETION_VALUES.map((value) => (
                    <option key={value} value={value}>
                      {COMPLETION_STATUS_LABELS[value]}
                    </option>
                  ))}
                </select>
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
                    aria-label="Search the attendance register"
                    className="ocms-input w-full py-2 pl-8 pr-8 text-xs sm:w-60"
                  />
                  {searchInput ? (
                    <button
                      type="button"
                      onClick={() => {
                        setSearchInput('')
                        updateParams({ q: null })
                      }}
                      aria-label="Clear register search"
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

            {actionError ? (
              <div
                role="alert"
                className="flex items-start gap-2 border-b border-red-200 bg-red-50 px-5 py-2.5 text-xs text-red-800"
              >
                <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span className="flex-1">{actionError}</span>
                <button
                  type="button"
                  onClick={() => setActionError(null)}
                  aria-label="Dismiss message"
                  className="text-red-700 hover:text-red-900"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            ) : null}

            {gradesError ? (
              <div
                role="status"
                className="border-b border-amber-200 bg-amber-50 px-5 py-2.5 text-xs text-amber-800"
              >
                {gradesError} Attendance records remain available.
              </div>
            ) : null}

            {listError ? (
              <div className="px-5 py-10 text-center" role="alert">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
                  <AlertCircle className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-sm font-semibold text-forest-900">
                  Unable to load the register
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
                Loading the register…
              </div>
            ) : data === null ? (
              <EmptyState
                icon={ClipboardList}
                title="Select a course register"
                description="Choose a course with assigned officers to mark attendance."
              />
            ) : data.items.length === 0 ? (
              <EmptyState
                icon={activeFilters ? Search : ClipboardList}
                title={
                  activeFilters
                    ? 'No officers match this view'
                    : 'This register is empty'
                }
                description={
                  activeFilters
                    ? 'Adjust the status filters or search term to widen the register.'
                    : 'Officers assigned to this course appear here automatically.'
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
                        Attendance
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Completion
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Feedback link
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Grade
                      </th>
                      <th scope="col" className="px-3 py-2.5 font-semibold">
                        Recorded
                      </th>
                      <th scope="col" className="px-5 py-2.5 font-semibold">
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-cream-200 bg-white">
                    {data.items.map((record, index) => {
                      const grade = grades[record.assignment_id] ?? null
                      const link = record.feedback
                      const canGrade =
                        canManageGrades && gradeIsRecordable(record.completion_status)
                      return (
                        <tr key={record.id} className="hover:bg-cream-50/60">
                          <td className="px-5 py-3 text-ink-500">
                            {(data.page - 1) * data.page_size + index + 1}
                          </td>
                          <td className="px-3 py-3">
                            <Link
                              to={`/officers/${record.officer.id}`}
                              className="font-semibold text-forest-900 hover:text-forest-700"
                            >
                              {record.officer.rank.abbreviation}{' '}
                              {record.officer.full_name}
                            </Link>
                            <p className="text-[11px] text-ink-500">
                              {record.officer.service_number}
                            </p>
                          </td>
                          <td className="px-3 py-3">
                            <AttendanceStatusBadge
                              status={record.attendance_status}
                            />
                          </td>
                          <td className="px-3 py-3">
                            <CompletionStatusBadge
                              status={record.completion_status}
                            />
                          </td>
                          <td className="px-3 py-3">
                            <FeedbackLinkCell
                              record={record}
                              canManage={canManageFeedback}
                              copied={copiedId === record.id}
                              reissuing={reissuingId === record.id}
                              onCopy={() =>
                                link ? handleCopy(record, link) : undefined
                              }
                              onReissue={() => handleReissue(record)}
                            />
                          </td>
                          <td className="px-3 py-3">
                            {grade ? (
                              <div className="flex flex-col items-start gap-1">
                                <GradeBadge grade={grade.grade} />
                                <span className="text-[11px] text-ink-500">
                                  {formatGradeScore(grade.score)}
                                </span>
                              </div>
                            ) : (
                              <span className="text-[11px] text-ink-500">
                                Not graded
                              </span>
                            )}
                          </td>
                          <td className="px-3 py-3 text-[11px] text-ink-600">
                            {record.recorded_at ? (
                              <>
                                {formatDateTime(record.recorded_at)}
                                {record.recorded_by ? (
                                  <span className="block text-ink-500">
                                    {record.recorded_by}
                                  </span>
                                ) : null}
                              </>
                            ) : (
                              <span className="text-ink-500">Not recorded</span>
                            )}
                          </td>
                          <td className="px-5 py-3">
                            <div className="flex flex-wrap items-center gap-1.5">
                              {canManageAttendance ? (
                                <button
                                  type="button"
                                  onClick={() => setAttendanceEditing(record)}
                                  className="ocms-btn-secondary px-2.5 py-1 text-[11px]"
                                >
                                  <ClipboardList
                                    className="h-3.5 w-3.5"
                                    aria-hidden="true"
                                  />
                                  Mark
                                </button>
                              ) : null}
                              {canManageGrades ? (
                                <button
                                  type="button"
                                  onClick={() => setGradingRecord(record)}
                                  disabled={!canGrade}
                                  title={
                                    canGrade
                                      ? undefined
                                      : 'Mark the course completed or incomplete before recording a grade.'
                                  }
                                  className="ocms-btn-secondary px-2.5 py-1 text-[11px]"
                                >
                                  <Award
                                    className="h-3.5 w-3.5"
                                    aria-hidden="true"
                                  />
                                  {grade ? 'Amend grade' : 'Grade'}
                                </button>
                              ) : null}
                              {!canManageAttendance && !canManageGrades ? (
                                <span className="text-[11px] text-ink-500">
                                  Read-only
                                </span>
                              ) : null}
                            </div>
                          </td>
                        </tr>
                      )
                    })}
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

      {attendanceEditing ? (
        <MarkAttendanceDialog
          record={attendanceEditing}
          onClose={() => setAttendanceEditing(null)}
          onSaved={handleAttendanceSaved}
        />
      ) : null}

      {gradingRecord ? (
        <GradeDialog
          record={gradingRecord}
          existing={grades[gradingRecord.assignment_id] ?? null}
          onClose={() => setGradingRecord(null)}
          onSaved={handleGradeSaved}
        />
      ) : null}
    </div>
  )
}

interface FeedbackLinkCellProps {
  record: AttendanceRecord
  canManage: boolean
  copied: boolean
  reissuing: boolean
  onCopy: () => void
  onReissue: () => void
}

function FeedbackLinkCell({
  record,
  canManage,
  copied,
  reissuing,
  onCopy,
  onReissue,
}: FeedbackLinkCellProps) {
  const link = record.feedback

  if (!link) {
    return (
      <span className="text-[11px] text-ink-500">
        Issued on completion
      </span>
    )
  }

  return (
    <div className="flex flex-col items-start gap-1">
      <FeedbackRequestBadge status={link.status} />
      {link.status === 'pending' && link.url ? (
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={onCopy}
            title={link.url}
            className="inline-flex items-center gap-1 text-[11px] font-semibold text-forest-800 hover:text-forest-900"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {copied ? 'Copied' : 'Copy link'}
          </button>
          {canManage ? (
            <button
              type="button"
              onClick={onReissue}
              disabled={reissuing}
              title="Rotate the token and issue a new link"
              className="inline-flex items-center gap-1 text-[11px] text-ink-500 hover:text-forest-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {reissuing ? (
                <LoaderCircle
                  className="h-3.5 w-3.5 animate-spin"
                  aria-hidden="true"
                />
              ) : (
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              Reissue
            </button>
          ) : null}
        </div>
      ) : null}
      {link.status === 'pending' ? (
        <span className="text-[11px] text-ink-500">
          Expires {formatDateTime(link.expires_at)}
        </span>
      ) : null}
      {link.status === 'submitted' && link.used_at ? (
        <span className="text-[11px] text-ink-500">
          {formatDateTime(link.used_at)}
        </span>
      ) : null}
      {link.status === 'revoked' && canManage ? (
        <button
          type="button"
          onClick={onReissue}
          disabled={reissuing}
          className="inline-flex items-center gap-1 text-[11px] text-ink-500 hover:text-forest-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {reissuing ? (
            <LoaderCircle
              className="h-3.5 w-3.5 animate-spin"
              aria-hidden="true"
            />
          ) : (
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          Reissue
        </button>
      ) : null}
    </div>
  )
}
