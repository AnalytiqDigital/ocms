import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Database,
  RefreshCw,
  ScanSearch,
  SearchX,
  Settings2,
  ShieldCheck,
  UsersRound,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { CourseDetailDialog } from '@/components/courses/CourseDetailDialog'
import { CourseEligibilityDialog } from '@/components/courses/CourseEligibilityDialog'
import { CourseEligibilityTable } from '@/components/courses/CourseEligibilityTable'
import {
  CourseFilters,
  type CourseFilterValues,
} from '@/components/courses/CourseFilters'
import { ReferenceDataDialog } from '@/components/courses/ReferenceDataDialog'
import { CourseEligibilityScreening } from '@/components/eligibility/CourseEligibilityScreening'
import { useAuth } from '@/context/AuthContext'
import { COURSE_STATUS_LABELS, courseApi } from '@/lib/courses'
import type {
  CourseDetail,
  CourseListResponse,
  CourseReference,
  CourseStatus,
  CourseSummary,
} from '@/types/courses'

const PAGE_SIZE = 20

const MANDATORY_CRITERIA = [
  {
    title: 'Eligible ranks',
    description: 'At least one rank must be selected.',
  },
  {
    title: 'Eligible corps',
    description: 'At least one corps must be selected.',
  },
  {
    title: 'Prerequisites',
    description: 'A prior course or written entry requirement is mandatory.',
  },
]

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export function CourseEligibilityPage() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const q = searchParams.get('q') ?? ''
  const statusParam = searchParams.get('status') ?? ''
  const status: CourseFilterValues['status'] =
    statusParam &&
    Object.prototype.hasOwnProperty.call(COURSE_STATUS_LABELS, statusParam)
      ? (statusParam as CourseStatus)
      : ''
  const categoryId = searchParams.get('category') ?? ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1
  const activeTab =
    searchParams.get('tab') === 'screening' ? 'screening' : 'rules'

  const [searchInput, setSearchInput] = useState(q)
  const [data, setData] = useState<CourseListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  const [reference, setReference] = useState<CourseReference | null>(null)
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [referenceAttempt, setReferenceAttempt] = useState(0)
  const [referenceDataOpen, setReferenceDataOpen] = useState(false)

  const [eligibilityTarget, setEligibilityTarget] = useState<{
    id: string
    title: string
  } | null>(null)

  const [detailCourseId, setDetailCourseId] = useState<string | null>(null)
  const [detailCourse, setDetailCourse] = useState<CourseDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)
  const [detailAttempt, setDetailAttempt] = useState(0)

  const canWrite = user?.permissions.includes('courses:write') ?? false
  const canManage = user?.permissions.includes('eligibility:manage') ?? false
  const canApprove = user?.permissions.includes('eligibility:approve') ?? false
  const canViewEligibility =
    user?.permissions.includes('eligibility:read') ?? false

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
    const controller = new AbortController()
    setReferenceError(null)
    courseApi
      .reference(controller.signal)
      .then((result) => {
        setReference(result)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          requestError instanceof Error
            ? requestError.message
            : 'Course reference data could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [referenceAttempt])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setListError(null)
    courseApi
      .list(
        {
          q: q || undefined,
          status: status || undefined,
          category_id: categoryId || undefined,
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
          requestError instanceof Error
            ? requestError.message
            : 'The eligibility configuration list could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [q, status, categoryId, page, refreshToken, updateParams])

  useEffect(() => {
    if (!detailCourseId) {
      setDetailCourse(null)
      setDetailError(null)
      setDetailLoading(false)
      return
    }
    const controller = new AbortController()
    setDetailLoading(true)
    setDetailError(null)
    courseApi
      .get(detailCourseId, controller.signal)
      .then((result) => {
        setDetailCourse(result)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setDetailError(
          requestError instanceof Error
            ? requestError.message
            : 'The course record could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setDetailLoading(false)
        }
      })
    return () => controller.abort()
  }, [detailCourseId, detailAttempt])

  const filterValues: CourseFilterValues = useMemo(
    () => ({
      search: searchInput,
      status,
      categoryId,
    }),
    [searchInput, status, categoryId],
  )

  const activeCount = [q, status, categoryId].filter(Boolean).length

  function handleFilterChange(patch: Partial<CourseFilterValues>) {
    if (patch.search !== undefined) {
      setSearchInput(patch.search)
      return
    }
    updateParams({
      status: patch.status !== undefined ? patch.status : status,
      category: patch.categoryId !== undefined ? patch.categoryId : categoryId,
    })
  }

  function handleClearFilters() {
    setSearchInput('')
    updateParams({ q: null, status: null, category: null })
  }

  function goToPage(nextPage: number) {
    updateParams(
      nextPage <= 1 ? { page: null } : { page: String(nextPage) },
      true,
    )
  }

  function handleConfigure(course: CourseSummary) {
    setEligibilityTarget({ id: course.id, title: course.title })
  }

  function handleView(course: CourseSummary) {
    setDetailCourse(null)
    setDetailCourseId(course.id)
  }

  function handleEligibilitySaved() {
    setEligibilityTarget(null)
    setRefreshToken((token) => token + 1)
  }

  function handleTabChange(nextTab: 'rules' | 'screening') {
    if (activeTab === nextTab) {
      return
    }
    setSearchParams(
      (current) => {
        const nextParams = new URLSearchParams(current)
        if (nextTab === 'screening') {
          nextParams.set('tab', 'screening')
        } else {
          nextParams.delete('tab')
        }
        nextParams.delete('page')
        return nextParams
      },
      { replace: true },
    )
  }

  const firstRow =
    data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Training operations"
        title="Course eligibility"
        description={
          activeTab === 'screening'
            ? 'Run the automated eligibility engine against a course and review every officer outcome. Authorised approvers can waive a failed or unverified criterion with an audit reason.'
            : 'Define the qualifying rules for every course. Rank, corps, and prerequisite are mandatory; officer type, time in rank, and years of service refine the rule.'
        }
        actions={
          activeTab === 'rules' && canWrite ? (
            <button
              type="button"
              onClick={() => setReferenceDataOpen(true)}
              className="ocms-btn-secondary"
            >
              <Database className="h-4 w-4" aria-hidden="true" />
              Officer types
            </button>
          ) : null
        }
      />

      <div
        role="tablist"
        aria-label="Course eligibility views"
        className="flex w-full max-w-md gap-1 rounded-xl border border-cream-200 bg-cream-50/70 p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'rules'}
          onClick={() => handleTabChange('rules')}
          className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'rules'
              ? 'bg-white text-forest-900 shadow-sm ring-1 ring-cream-200'
              : 'text-ink-500 hover:text-forest-800'
          }`}
        >
          <Settings2 className="h-3.5 w-3.5" aria-hidden="true" />
          Rule configuration
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'screening'}
          onClick={() => handleTabChange('screening')}
          className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'screening'
              ? 'bg-white text-forest-900 shadow-sm ring-1 ring-cream-200'
              : 'text-ink-500 hover:text-forest-800'
          }`}
        >
          <ScanSearch className="h-3.5 w-3.5" aria-hidden="true" />
          Screening dashboard
        </button>
      </div>

      {activeTab === 'screening' ? (
        <CourseEligibilityScreening
          canView={canViewEligibility}
          canRun={canManage}
          canApprove={canApprove}
        />
      ) : (
        <>

      <section
        className="ocms-card p-4"
        aria-label="Mandatory eligibility criteria"
      >
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-forest-700" aria-hidden="true" />
          <p className="text-xs font-semibold text-forest-900">
            Every nomination is checked against three mandatory criteria
          </p>
        </div>
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          {MANDATORY_CRITERIA.map((criterion) => (
            <div
              key={criterion.title}
              className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2"
            >
              <p className="text-[11px] font-semibold text-forest-900">
                {criterion.title}
              </p>
              <p className="mt-0.5 text-[11px] leading-4 text-ink-500">
                {criterion.description}
              </p>
            </div>
          ))}
        </div>
        <p className="mt-3 flex items-start gap-2 text-[11px] leading-4 text-ink-600">
          <UsersRound className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-500" aria-hidden="true" />
          Officer type is optional; leaving it blank allows every cadre. A
          course cannot be published while any mandatory criterion is missing.
        </p>
      </section>

      {referenceError ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-5 text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            Reference data could not be loaded, so filter options may be
            incomplete. {referenceError}
          </p>
        </div>
      ) : null}

      <CourseFilters
        reference={reference}
        values={filterValues}
        onChange={handleFilterChange}
        onClear={handleClearFilters}
        activeCount={activeCount}
      />

      <section
        className="ocms-card overflow-hidden"
        aria-labelledby="eligibility-configuration"
      >
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2
              id="eligibility-configuration"
              className="text-sm font-semibold text-forest-900"
            >
              Eligibility configuration
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Loading course eligibility…'
                : data
                  ? `${data.total} course${data.total === 1 ? '' : 's'} ${
                      activeCount > 0 ? 'matching filters' : 'with eligibility rules'
                    }${loading ? ' · updating…' : ''}`
                  : 'Eligibility configuration unavailable'}
            </p>
          </div>
          {data && data.total > 0 ? (
            <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
              Showing {firstRow}–{lastRow} of {data.total}
            </p>
          ) : null}
        </header>

        {listError ? (
          <div className="px-5 py-10 text-center" role="alert">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-forest-900">
              Unable to load the eligibility configuration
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
          <CourseEligibilityTable
            courses={[]}
            loading
            canManage={canManage}
            onConfigure={() => undefined}
            onView={() => undefined}
          />
        ) : data && data.items.length > 0 ? (
          <CourseEligibilityTable
            courses={data.items}
            canManage={canManage}
            onConfigure={handleConfigure}
            onView={handleView}
          />
        ) : activeCount > 0 ? (
          <EmptyState
            icon={SearchX}
            title="No courses match these filters"
            description="Adjust the search term, status, or category to find the course whose eligibility you want to configure."
            action={
              <button
                type="button"
                onClick={handleClearFilters}
                className="ocms-btn-secondary"
              >
                Clear all filters
              </button>
            }
          />
        ) : (
          <EmptyState
            icon={ClipboardCheck}
            title="No courses are configured yet"
            description="Create a course from the catalogue to define its mandatory rank, corps, and prerequisite criteria."
          />
        )}

        {data && data.pages > 1 ? (
          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-cream-200 bg-cream-50/60 px-5 py-3">
            <p className="text-xs text-ink-500">
              Page {data.page} of {data.pages}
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

      {eligibilityTarget ? (
        <CourseEligibilityDialog
          courseId={eligibilityTarget.id}
          courseTitle={eligibilityTarget.title}
          reference={reference}
          onClose={() => setEligibilityTarget(null)}
          onSaved={handleEligibilitySaved}
        />
      ) : null}

      {detailCourseId ? (
        <CourseDetailDialog
          course={detailCourse}
          loading={detailLoading}
          error={detailError}
          canWrite={false}
          canManageEligibility={canManage}
          onClose={() => setDetailCourseId(null)}
          onRetry={() => setDetailAttempt((attempt) => attempt + 1)}
          onEdit={() => undefined}
          onConfigureEligibility={(course) => {
            setDetailCourseId(null)
            setEligibilityTarget({ id: course.id, title: course.title })
          }}
          onChanged={() => setRefreshToken((token) => token + 1)}
        />
      ) : null}

      {referenceDataOpen ? (
        <ReferenceDataDialog
          tabs={['officer_type']}
          onClose={() => setReferenceDataOpen(false)}
          onCreated={() => setReferenceAttempt((attempt) => attempt + 1)}
        />
      ) : null}
        </>
      )}
    </div>
  )
}
