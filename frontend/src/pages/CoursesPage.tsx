import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Database,
  GraduationCap,
  Plus,
  RefreshCw,
  SearchX,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { CourseDetailDialog } from '@/components/courses/CourseDetailDialog'
import { CourseEligibilityDialog } from '@/components/courses/CourseEligibilityDialog'
import {
  CourseFilters,
  type CourseFilterValues,
} from '@/components/courses/CourseFilters'
import { CourseFormDialog } from '@/components/courses/CourseFormDialog'
import { CoursesTable } from '@/components/courses/CoursesTable'
import { ReferenceDataDialog } from '@/components/courses/ReferenceDataDialog'
import { useAuth } from '@/context/AuthContext'
import { COURSE_STATUS_LABELS, courseApi } from '@/lib/courses'
import type {
  CourseDetail,
  CourseListResponse,
  CourseReference,
  CourseStatus,
} from '@/types/courses'

const PAGE_SIZE = 20

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export function CoursesPage() {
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

  const [searchInput, setSearchInput] = useState(q)
  const [data, setData] = useState<CourseListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  const [reference, setReference] = useState<CourseReference | null>(null)
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [referenceAttempt, setReferenceAttempt] = useState(0)

  const [createOpen, setCreateOpen] = useState(false)
  const [editCourse, setEditCourse] = useState<CourseDetail | null>(null)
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
  const canManageEligibility =
    user?.permissions.includes('eligibility:manage') ?? false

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
            : 'The course catalogue could not be loaded.',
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

  function handleOpenCourse(courseId: string) {
    setDetailCourse(null)
    setDetailCourseId(courseId)
  }

  function handleCloseDetail() {
    setDetailCourseId(null)
    setDetailCourse(null)
  }

  function handleCourseChanged(updated: CourseDetail) {
    setDetailCourse(updated)
    setRefreshToken((token) => token + 1)
  }

  function handleEditCourse(course: CourseDetail) {
    setDetailCourseId(null)
    setDetailCourse(null)
    setEditCourse(course)
  }

  function handleConfigureEligibility(course: CourseDetail) {
    setDetailCourseId(null)
    setDetailCourse(null)
    setEligibilityTarget({ id: course.id, title: course.title })
  }

  function handleFormSaved(saved: CourseDetail) {
    setCreateOpen(false)
    setEditCourse(null)
    setRefreshToken((token) => token + 1)
    setDetailCourse(saved)
    setDetailCourseId(saved.id)
  }

  function handleEligibilitySaved(saved: CourseDetail) {
    setEligibilityTarget(null)
    setRefreshToken((token) => token + 1)
    setDetailCourse(saved)
    setDetailCourseId(saved.id)
  }

  const firstRow =
    data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Course management"
        title="Courses"
        description="Maintain the Nigerian Army course catalogue, capacity, financials, and the mandatory rank, corps, and prerequisite eligibility criteria."
        actions={
          canWrite ? (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setReferenceDataOpen(true)}
                className="ocms-btn-secondary"
              >
                <Database className="h-4 w-4" aria-hidden="true" />
                Reference data
              </button>
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="ocms-btn-primary"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                New course
              </button>
            </div>
          ) : null
        }
      />

      {referenceError ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-5 text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            Reference data could not be loaded, so filters and course forms may
            be incomplete. {referenceError}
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
        aria-labelledby="course-catalogue"
      >
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2
              id="course-catalogue"
              className="text-sm font-semibold text-forest-900"
            >
              Course catalogue
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Loading course records…'
                : data
                  ? `${data.total} course${data.total === 1 ? '' : 's'} ${
                      activeCount > 0 ? 'matching filters' : 'in the catalogue'
                    }${loading ? ' · updating…' : ''}`
                  : 'Course records unavailable'}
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
              Unable to load the course catalogue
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
          <CoursesTable courses={[]} loading onOpen={() => undefined} />
        ) : data && data.items.length > 0 ? (
          <CoursesTable
            courses={data.items}
            onOpen={(course) => handleOpenCourse(course.id)}
          />
        ) : activeCount > 0 ? (
          <EmptyState
            icon={SearchX}
            title="No courses match these filters"
            description="Adjust the search term, status, or category to broaden the catalogue results."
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
            icon={GraduationCap}
            title="The course catalogue is empty"
            description="Create a course with its mandatory rank, corps, and prerequisite criteria, or seed the legacy catalogue from the backend."
            action={
              canWrite ? (
                <button
                  type="button"
                  onClick={() => setCreateOpen(true)}
                  className="ocms-btn-primary"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Create course
                </button>
              ) : undefined
            }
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

      {createOpen ? (
        <CourseFormDialog
          mode="create"
          reference={reference}
          onClose={() => setCreateOpen(false)}
          onSaved={handleFormSaved}
          onReferenceChanged={() => setReferenceAttempt((attempt) => attempt + 1)}
        />
      ) : null}

      {editCourse ? (
        <CourseFormDialog
          mode="edit"
          course={editCourse}
          reference={reference}
          onClose={() => setEditCourse(null)}
          onSaved={handleFormSaved}
          onReferenceChanged={() => setReferenceAttempt((attempt) => attempt + 1)}
        />
      ) : null}

      {detailCourseId ? (
        <CourseDetailDialog
          course={detailCourse}
          loading={detailLoading}
          error={detailError}
          canWrite={canWrite}
          canManageEligibility={canManageEligibility}
          onClose={handleCloseDetail}
          onRetry={() => setDetailAttempt((attempt) => attempt + 1)}
          onEdit={handleEditCourse}
          onConfigureEligibility={handleConfigureEligibility}
          onChanged={handleCourseChanged}
        />
      ) : null}

      {eligibilityTarget && reference ? (
        <CourseEligibilityDialog
          courseId={eligibilityTarget.id}
          courseTitle={eligibilityTarget.title}
          reference={reference}
          onClose={() => setEligibilityTarget(null)}
          onSaved={handleEligibilitySaved}
        />
      ) : null}

      {referenceDataOpen ? (
        <ReferenceDataDialog
          onClose={() => setReferenceDataOpen(false)}
          onCreated={() => setReferenceAttempt((attempt) => attempt + 1)}
        />
      ) : null}
    </div>
  )
}
