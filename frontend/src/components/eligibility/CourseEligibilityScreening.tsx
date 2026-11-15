import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  BadgeCheck,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Clock3,
  LoaderCircle,
  Play,
  RefreshCw,
  Search,
  SearchX,
  ShieldCheck,
  UsersRound,
  X,
  XCircle,
  type LucideIcon,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { ApproveExceptionDialog } from '@/components/eligibility/ApproveExceptionDialog'
import { EligibilityDetailDialog } from '@/components/eligibility/EligibilityDetailDialog'
import { EligibilityResultsTable } from '@/components/eligibility/EligibilityResultsTable'
import { ApiError, fetchAllPages } from '@/lib/api'
import { courseApi } from '@/lib/courses'
import { formatDateTime } from '@/lib/format'
import {
  ELIGIBILITY_CATEGORY_LABELS,
  ELIGIBILITY_CATEGORY_ORDER,
  eligibilityApi,
} from '@/lib/eligibility'
import type { CourseSummary } from '@/types/courses'
import type {
  CourseEligibilityEvaluation,
  CourseEligibilityResults,
  EligibilityCategory,
} from '@/types/eligibility'

const PAGE_SIZE = 20

interface CourseEligibilityScreeningProps {
  canView: boolean
  canRun: boolean
  canApprove: boolean
}

interface SummaryCard {
  key: EligibilityCategory | ''
  label: string
  icon: LucideIcon
  tone: string
}

const SUMMARY_CARDS: SummaryCard[] = [
  {
    key: '',
    label: 'Assessed',
    icon: UsersRound,
    tone: 'text-forest-700',
  },
  {
    key: 'eligible',
    label: ELIGIBILITY_CATEGORY_LABELS.eligible,
    icon: BadgeCheck,
    tone: 'text-emerald-700',
  },
  {
    key: 'pending_verification',
    label: ELIGIBILITY_CATEGORY_LABELS.pending_verification,
    icon: Clock3,
    tone: 'text-amber-700',
  },
  {
    key: 'not_eligible',
    label: ELIGIBILITY_CATEGORY_LABELS.not_eligible,
    icon: XCircle,
    tone: 'text-red-700',
  },
  {
    key: 'exception_approved',
    label: ELIGIBILITY_CATEGORY_LABELS.exception_approved,
    icon: ShieldCheck,
    tone: 'text-indigo-700',
  },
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

export function CourseEligibilityScreening({
  canView,
  canRun,
  canApprove,
}: CourseEligibilityScreeningProps) {
  const [searchParams, setSearchParams] = useSearchParams()

  const selectedCourseId = searchParams.get('course') ?? ''
  const categoryParam = searchParams.get('screen_category') ?? ''
  const category: EligibilityCategory | '' = ELIGIBILITY_CATEGORY_ORDER.includes(
    categoryParam as EligibilityCategory,
  )
    ? (categoryParam as EligibilityCategory)
    : ''
  const screenQ = searchParams.get('screen_q') ?? ''
  const pageParam = Number(searchParams.get('screen_page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [courses, setCourses] = useState<CourseSummary[]>([])
  const [coursesLoading, setCoursesLoading] = useState(true)
  const [coursesError, setCoursesError] = useState<string | null>(null)
  const [coursesAttempt, setCoursesAttempt] = useState(0)

  const [data, setData] = useState<CourseEligibilityResults | null>(null)
  const [resultsLoading, setResultsLoading] = useState(false)
  const [resultsError, setResultsError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  const [runLoading, setRunLoading] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const [searchInput, setSearchInput] = useState(screenQ)
  const [detailTarget, setDetailTarget] =
    useState<CourseEligibilityEvaluation | null>(null)
  const [approveTarget, setApproveTarget] =
    useState<CourseEligibilityEvaluation | null>(null)

  const selectedCourse = useMemo(
    () => courses.find((course) => course.id === selectedCourseId) ?? null,
    [courses, selectedCourseId],
  )
  const rulesIncomplete =
    selectedCourse !== null && !selectedCourse.eligibility_complete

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
            next.delete('screen_page')
          }
          return next
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  useEffect(() => {
    if (!canView) {
      setCoursesLoading(false)
      return
    }
    const controller = new AbortController()
    setCoursesLoading(true)
    setCoursesError(null)
    fetchAllPages(
      (page) =>
        courseApi.list({ page, page_size: 100 }, controller.signal),
      controller.signal,
    )
      .then(({ items }) => {
        setCourses(items.filter((course) => course.status !== 'archived'))
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setCoursesError(
          errorMessage(
            requestError,
            'The course catalogue could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setCoursesLoading(false)
        }
      })
    return () => controller.abort()
  }, [canView, coursesAttempt])

  useEffect(() => {
    if (!canView || coursesLoading || coursesError || courses.length === 0) {
      return
    }
    if (selectedCourseId && courses.some((course) => course.id === selectedCourseId)) {
      return
    }
    const preferred =
      courses.find((course) => course.eligibility_complete) ?? courses[0]
    if (!preferred) {
      return
    }
    updateParams({ course: preferred.id }, true)
  }, [
    canView,
    coursesLoading,
    coursesError,
    courses,
    selectedCourseId,
    updateParams,
  ])

  useEffect(() => {
    setSearchInput(screenQ)
  }, [screenQ])

  useEffect(() => {
    const trimmed = searchInput.trim()
    if (trimmed === screenQ) {
      return
    }
    const timer = window.setTimeout(() => {
      updateParams({ screen_q: trimmed })
    }, 350)
    return () => window.clearTimeout(timer)
  }, [searchInput, screenQ, updateParams])

  useEffect(() => {
    if (!canView || !selectedCourseId) {
      setData(null)
      setResultsError(null)
      setResultsLoading(false)
      return
    }
    const controller = new AbortController()
    setResultsLoading(true)
    setResultsError(null)
    eligibilityApi
      .results(
        selectedCourseId,
        {
          category: category || undefined,
          q: screenQ || undefined,
          page,
          page_size: PAGE_SIZE,
        },
        controller.signal,
      )
      .then((response) => {
        if (response.pages > 0 && page > response.pages) {
          updateParams({ screen_page: String(response.pages) }, true)
          return
        }
        setData(response)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setResultsError(
          errorMessage(
            requestError,
            'The screening results could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setResultsLoading(false)
        }
      })
    return () => controller.abort()
  }, [canView, selectedCourseId, category, screenQ, page, refreshToken, updateParams])

  function handleCourseChange(nextCourseId: string) {
    setData(null)
    setRunError(null)
    setNotice(null)
    setDetailTarget(null)
    setApproveTarget(null)
    setSearchInput('')
    updateParams({
      course: nextCourseId || null,
      screen_category: null,
      screen_q: null,
    })
  }

  async function handleRun() {
    if (!selectedCourseId || runLoading) {
      return
    }
    setRunLoading(true)
    setRunError(null)
    setNotice(null)
    try {
      const response = await eligibilityApi.run(selectedCourseId)
      setData(response)
      setSearchInput('')
      updateParams(
        { screen_category: null, screen_q: null, screen_page: null },
        true,
      )
      setNotice(
        `Assessment completed — ${response.summary.total} active officer${
          response.summary.total === 1 ? '' : 's'
        } evaluated.`,
      )
    } catch (requestError) {
      setRunError(
        errorMessage(
          requestError,
          'The eligibility assessment could not be completed.',
        ),
      )
    } finally {
      setRunLoading(false)
    }
  }

  function handleApproved(updated: CourseEligibilityEvaluation) {
    setApproveTarget(null)
    setDetailTarget(null)
    setNotice(`Exception approved for ${updated.officer.full_name}.`)
    setRefreshToken((token) => token + 1)
  }

  function handleCategoryChange(next: EligibilityCategory | '') {
    updateParams({ screen_category: next || null })
  }

  function clearFilters() {
    setSearchInput('')
    updateParams({ screen_category: null, screen_q: null })
  }

  function goToPage(nextPage: number) {
    updateParams(
      nextPage <= 1 ? { screen_page: null } : { screen_page: String(nextPage) },
      true,
    )
  }

  const summary = data?.summary ?? {
    total: 0,
    eligible: 0,
    not_eligible: 0,
    pending_verification: 0,
    exception_approved: 0,
  }
  const activeFilters = category !== '' || screenQ.trim() !== ''
  const hasRun = data !== null && data.last_evaluated_at !== null
  const firstRow =
    data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0
  const summaryValue = (key: EligibilityCategory | ''): number =>
    key === '' ? summary.total : summary[key]

  if (!canView) {
    return (
      <EmptyState
        icon={ShieldCheck}
        title="Screening is restricted"
        description="Your account does not include the eligibility:read permission. Contact a super administrator to request screening access."
      />
    )
  }

  return (
    <div className="space-y-4">
      <section className="ocms-card p-4 sm:p-5" aria-labelledby="screening-controls">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="w-full max-w-xl">
            <label htmlFor="screening-course" className="ocms-label">
              Course
            </label>
            <select
              id="screening-course"
              value={selectedCourseId}
              onChange={(event) => handleCourseChange(event.target.value)}
              disabled={coursesLoading || courses.length === 0}
              className="ocms-input"
            >
              <option value="">
                {coursesLoading ? 'Loading courses…' : 'Select a course'}
              </option>
              {courses.map((course) => (
                <option key={course.id} value={course.id}>
                  {course.code} — {course.title}
                  {course.eligibility_complete ? '' : ' (rules incomplete)'}
                </option>
              ))}
            </select>
            <p className="mt-1.5 text-[11px] text-ink-500">
              Archived courses are excluded. Screening evaluates every active
              officer record against the selected course rules.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 lg:justify-end">
            <p className="text-[11px] text-ink-500">
              {hasRun
                ? `Last run ${formatDateTime(data?.last_evaluated_at ?? null)}`
                : 'Not yet assessed'}
            </p>
            {canRun ? (
              <button
                type="button"
                onClick={handleRun}
                disabled={
                  !selectedCourseId || runLoading || rulesIncomplete || coursesLoading
                }
                className="ocms-btn-primary"
              >
                {runLoading ? (
                  <LoaderCircle
                    className="h-4 w-4 animate-spin"
                    aria-hidden="true"
                  />
                ) : (
                  <Play className="h-4 w-4" aria-hidden="true" />
                )}
                {hasRun ? 'Re-run assessment' : 'Run assessment'}
              </button>
            ) : (
              <p className="max-w-xs text-[11px] leading-4 text-ink-500">
                Read-only screening. Running assessments requires the
                eligibility:manage permission.
              </p>
            )}
          </div>
        </div>

        {rulesIncomplete && selectedCourse ? (
          <div
            role="status"
            className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-5 text-amber-900"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <p>
              {selectedCourse.code} cannot be assessed yet. Complete its
              mandatory eligibility rules
              {selectedCourse.eligibility_gaps.length > 0
                ? `: ${selectedCourse.eligibility_gaps.join(', ')}`
                : ''}
              .
            </p>
          </div>
        ) : null}

        {runError ? (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <p>{runError}</p>
          </div>
        ) : null}

        {notice ? (
          <div
            role="status"
            className="mt-4 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs leading-5 text-emerald-900"
          >
            <BadgeCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <p>{notice}</p>
          </div>
        ) : null}
      </section>

      {coursesError ? (
        <div className="ocms-card px-5 py-10 text-center" role="alert">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="mt-4 text-sm font-semibold text-forest-900">
            Unable to load the course catalogue
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
            {coursesError}
          </p>
          <button
            type="button"
            onClick={() => setCoursesAttempt((attempt) => attempt + 1)}
            className="ocms-btn-secondary mt-4"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Retry
          </button>
        </div>
      ) : coursesLoading ? (
        <div className="ocms-card px-5 py-10 text-center text-sm text-ink-500" role="status">
          Loading the course catalogue…
        </div>
      ) : courses.length === 0 ? (
        <div className="ocms-card">
          <EmptyState
            icon={ClipboardCheck}
            title="No courses available for screening"
            description="Create a course and configure its eligibility rules before screening officers."
          />
        </div>
      ) : (
        <>
          <section
            className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5"
            aria-label="Eligibility summary"
          >
            {SUMMARY_CARDS.map((card) => {
              const Icon = card.icon
              const active = category === card.key
              return (
                <button
                  key={card.label}
                  type="button"
                  onClick={() => handleCategoryChange(card.key)}
                  disabled={data === null}
                  aria-pressed={active}
                  className={`ocms-card flex flex-col gap-1 px-4 py-3 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                    active
                      ? 'border-forest-700 ring-2 ring-forest-700/15'
                      : 'hover:border-gold-400'
                  }`}
                >
                  <span className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                    <Icon
                      className={`h-3.5 w-3.5 ${card.tone}`}
                      aria-hidden="true"
                    />
                    {card.label}
                  </span>
                  <span className="text-2xl font-semibold leading-7 text-forest-900">
                    {summaryValue(card.key)}
                  </span>
                </button>
              )
            })}
          </section>

          <section
            className="ocms-card overflow-hidden"
            aria-labelledby="screening-results"
          >
            <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
              <div>
                <h2
                  id="screening-results"
                  className="text-sm font-semibold text-forest-900"
                >
                  {category
                    ? `${ELIGIBILITY_CATEGORY_LABELS[category]} officers`
                    : 'Screening results'}
                </h2>
                <p className="mt-0.5 text-xs text-ink-500">
                  {data
                    ? `${data.total} officer${data.total === 1 ? '' : 's'} in this view${
                        resultsLoading ? ' · updating…' : ''
                      }`
                    : 'Select a course and run the assessment to begin.'}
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
                    placeholder="Search name or service number"
                    aria-label="Search officers by name or service number"
                    disabled={!selectedCourseId || data === null}
                    className="ocms-input w-full py-2 pl-8 pr-8 text-xs sm:w-64"
                  />
                  {searchInput ? (
                    <button
                      type="button"
                      onClick={() => {
                        setSearchInput('')
                        updateParams({ screen_q: null })
                      }}
                      aria-label="Clear officer search"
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

            {resultsError ? (
              <div className="px-5 py-10 text-center" role="alert">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
                  <AlertCircle className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-sm font-semibold text-forest-900">
                  Unable to load the screening results
                </h3>
                <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
                  {resultsError}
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
            ) : resultsLoading && data === null ? (
              <EligibilityResultsTable
                evaluations={[]}
                loading
                canApprove={false}
                onDetails={() => undefined}
                onApprove={() => undefined}
              />
            ) : data === null ? (
              <EmptyState
                icon={ClipboardCheck}
                title="No assessment has been run"
                description={
                  canRun
                    ? 'Run the eligibility engine to compare every officer against this course rule.'
                    : 'An administrator with the eligibility:manage permission must run the assessment first.'
                }
                action={
                  canRun ? (
                    <button
                      type="button"
                      onClick={handleRun}
                      disabled={runLoading || rulesIncomplete}
                      className="ocms-btn-primary"
                    >
                      {runLoading ? (
                        <LoaderCircle
                          className="h-4 w-4 animate-spin"
                          aria-hidden="true"
                        />
                      ) : (
                        <Play className="h-4 w-4" aria-hidden="true" />
                      )}
                      Run assessment
                    </button>
                  ) : undefined
                }
              />
            ) : summary.total === 0 ? (
              <EmptyState
                icon={ClipboardCheck}
                title="No officers have been assessed"
                description={
                  data.last_evaluated_at === null
                    ? 'The engine found no officer records to evaluate. Add officer records and run the assessment again.'
                    : 'No persisted evaluations exist for this course yet.'
                }
                action={
                  canRun ? (
                    <button
                      type="button"
                      onClick={handleRun}
                      disabled={runLoading}
                      className="ocms-btn-primary"
                    >
                      <Play className="h-4 w-4" aria-hidden="true" />
                      Run assessment
                    </button>
                  ) : undefined
                }
              />
            ) : data.items.length === 0 ? (
              <EmptyState
                icon={SearchX}
                title="No officers match this view"
                description="Adjust the category filter or search term to widen the screening results."
                action={
                  <button
                    type="button"
                    onClick={clearFilters}
                    className="ocms-btn-secondary"
                  >
                    Clear filters
                  </button>
                }
              />
            ) : (
              <EligibilityResultsTable
                evaluations={data.items}
                canApprove={canApprove}
                onDetails={setDetailTarget}
                onApprove={setApproveTarget}
              />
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

      {detailTarget ? (
        <EligibilityDetailDialog
          evaluation={detailTarget}
          canApprove={canApprove}
          onClose={() => setDetailTarget(null)}
          onApprove={(evaluation) => {
            setDetailTarget(null)
            setApproveTarget(evaluation)
          }}
        />
      ) : null}

      {approveTarget && selectedCourseId ? (
        <ApproveExceptionDialog
          courseId={selectedCourseId}
          evaluation={approveTarget}
          onClose={() => setApproveTarget(null)}
          onApproved={handleApproved}
        />
      ) : null}
    </div>
  )
}
