import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  BadgeCheck,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  LayoutGrid,
  ListFilter,
  Plus,
  RefreshCw,
  Search,
  ShieldPlus,
  UserRoundCheck,
  UsersRound,
  X,
  XCircle,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { EligibleNominationCandidates } from '@/components/nominations/EligibleNominationCandidates'
import { NewNominationDialog } from '@/components/nominations/NewNominationDialog'
import { NominationBoard } from '@/components/nominations/NominationBoard'
import { NominationDetailDialog } from '@/components/nominations/NominationDetailDialog'
import { NominationTable } from '@/components/nominations/NominationTable'
import { OverrideInjectDialog } from '@/components/nominations/OverrideInjectDialog'
import { useAuth } from '@/context/AuthContext'
import { courseApi } from '@/lib/courses'
import { ApiError, fetchAllPages } from '@/lib/api'
import {
  nominationQueueCount,
  nominationsApi,
} from '@/lib/nominations'
import type { CourseSummary } from '@/types/courses'
import type { NominationDetail, NominationListResponse } from '@/types/workflow'

const BOARD_PAGE_SIZE = 100
const REGISTER_PAGE_SIZE = 20

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message
  }
  return error instanceof Error ? error.message : fallback
}

export function NominationsPage() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const tab = searchParams.get('tab') === 'register' ? 'register' : 'board'
  const courseId = searchParams.get('course') ?? ''
  const q = searchParams.get('q') ?? ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [searchInput, setSearchInput] = useState(q)
  const [courses, setCourses] = useState<CourseSummary[]>([])
  const [data, setData] = useState<NominationListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  const [detailId, setDetailId] = useState<string | null>(null)
  const [newNomination, setNewNomination] = useState<{
    courseId: string
    officerId?: string
  } | null>(null)
  const [overrideOpen, setOverrideOpen] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)

  const canCreate = user?.permissions.includes('nominations:create') ?? false
  const canOverride =
    user?.permissions.includes('nominations:approve') ?? false
  const canReadAssignments =
    user?.permissions.includes('assignments:read') ?? false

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
        setCourses([])
      })
    return () => controller.abort()
  }, [])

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
    setLoading(true)
    setListError(null)
    nominationsApi
      .list(
        {
          course_id: courseId || undefined,
          q: q || undefined,
          page: tab === 'register' ? page : 1,
          page_size: tab === 'board' ? BOARD_PAGE_SIZE : REGISTER_PAGE_SIZE,
        },
        controller.signal,
      )
      .then((response) => {
        if (
          tab === 'register' &&
          response.pages > 0 &&
          page > response.pages
        ) {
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
            'The nomination register could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [tab, courseId, q, page, refreshToken, updateParams])

  const summary = data?.summary ?? {
    total: 0,
    draft: 0,
    submitted: 0,
    under_review: 0,
    recommended: 0,
    approved: 0,
    rejected: 0,
    returned_for_correction: 0,
    withdrawn: 0,
  }

  const closedCount = summary.rejected + summary.withdrawn
  const queueCount = nominationQueueCount(summary)
  const activeFilters = Boolean(courseId || q.trim())
  const activeTab = tab

  const summaryCards = useMemo(
    () => [
      {
        label: 'Total nominations',
        value: summary.total,
        icon: UsersRound,
        tone: 'text-forest-700',
      },
      {
        label: 'Awaiting decision',
        value: queueCount,
        icon: UserRoundCheck,
        tone: 'text-amber-700',
      },
      {
        label: 'Approved',
        value: summary.approved,
        icon: CheckCircle2,
        tone: 'text-emerald-700',
      },
      {
        label: 'Rejected / withdrawn',
        value: closedCount,
        icon: XCircle,
        tone: 'text-red-700',
      },
    ],
    [summary, queueCount, closedCount],
  )

  const firstRow =
    data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0
  const boardTruncated =
    tab === 'board' && data !== null && data.total > data.items.length

  function handleTabChange(nextTab: 'board' | 'register') {
    if (nextTab === tab) {
      return
    }
    updateParams({ tab: nextTab === 'register' ? 'register' : null })
  }

  function goToPage(nextPage: number) {
    updateParams(
      nextPage <= 1 ? { page: null } : { page: String(nextPage) },
      true,
    )
  }

  function clearFilters() {
    setSearchInput('')
    updateParams({ course: null, q: null })
  }

  function handleCreated() {
    setNewNomination(null)
    setNotice('Nomination created and added to the workflow board.')
    setRefreshToken((token) => token + 1)
  }

  function handleInjected(detail: NominationDetail) {
    setOverrideOpen(false)
    setNotice(
      detail.status === 'approved'
        ? `Manual override recorded: ${detail.officer.full_name} placed directly on the ${detail.course.code} roster.`
        : `Manual override recorded: ${detail.officer.full_name} injected into the ${detail.course.code} nomination pool.`,
    )
    setRefreshToken((token) => token + 1)
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Training operations"
        title="Nominations & Approvals"
        description="Review live course-eligible officers, nominate candidates individually or in bulk, track every workflow step, and let approving authorities record auditable decisions. Approval automatically creates the course assignment."
        actions={
          canCreate || canOverride || canReadAssignments ? (
            <div className="flex flex-wrap gap-2">
              {canReadAssignments ? (
                <Link
                  to="/course-assignments"
                  className="ocms-btn-secondary"
                >
                  <UsersRound className="h-4 w-4" aria-hidden="true" />
                  Assignments & rosters
                </Link>
              ) : null}
              {canOverride ? (
                <button
                  type="button"
                  onClick={() => setOverrideOpen(true)}
                  className="ocms-btn-secondary"
                >
                  <ShieldPlus className="h-4 w-4" aria-hidden="true" />
                  Manual override
                </button>
              ) : null}
              {canCreate ? (
                <button
                  type="button"
                  onClick={() => setNewNomination({ courseId })}
                  className="ocms-btn-primary"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  New nomination
                </button>
              ) : null}
            </div>
          ) : null
        }
      />

      <section
        className="grid grid-cols-2 gap-2 sm:grid-cols-4"
        aria-label="Nomination summary"
      >
        {summaryCards.map((card) => {
          const Icon = card.icon
          return (
            <div key={card.label} className="ocms-card px-4 py-3">
              <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                <Icon className={`h-3.5 w-3.5 ${card.tone}`} aria-hidden="true" />
                {card.label}
              </p>
              <p className="mt-1 text-2xl font-semibold leading-7 text-forest-900">
                {card.value}
              </p>
            </div>
          )
        })}
      </section>

      <section
        className="ocms-card flex flex-col gap-3 p-4 sm:flex-row sm:items-end sm:justify-between"
        aria-label="Nomination filters"
      >
        <div className="w-full max-w-sm">
          <label htmlFor="nomination-filter-course" className="ocms-label">
            Course
          </label>
          <select
            id="nomination-filter-course"
            value={courseId}
            onChange={(event) => updateParams({ course: event.target.value })}
            className="ocms-input"
          >
            <option value="">All courses</option>
            {courses.map((course) => (
              <option key={course.id} value={course.id}>
                {course.code} — {course.title}
              </option>
            ))}
          </select>
        </div>

        <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-end">
          <div className="relative w-full sm:w-64">
            <label htmlFor="nomination-filter-q" className="ocms-label">
              Search
            </label>
            <Search
              className="pointer-events-none absolute bottom-2.5 left-3 h-3.5 w-3.5 text-ink-500"
              aria-hidden="true"
            />
            <input
              id="nomination-filter-q"
              type="search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Officer, service number, course"
              className="ocms-input w-full py-2 pl-8 pr-8 text-xs"
            />
            {searchInput ? (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('')
                  updateParams({ q: null })
                }}
                aria-label="Clear search"
                className="absolute bottom-2 right-2 flex h-5 w-5 items-center justify-center rounded text-ink-500 hover:text-forest-900"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            ) : null}
          </div>
          {activeFilters ? (
            <button
              type="button"
              onClick={clearFilters}
              className="ocms-btn-secondary px-3 py-2 text-xs"
            >
              <ListFilter className="h-3.5 w-3.5" aria-hidden="true" />
              Clear filters
            </button>
          ) : null}
        </div>
      </section>

      {canCreate ? (
        <EligibleNominationCandidates
          course={courses.find((course) => course.id === courseId) ?? null}
          refreshToken={refreshToken}
          onNominate={(selectedCourseId, officerId) =>
            setNewNomination({ courseId: selectedCourseId, officerId })
          }
          onBulkCompleted={() =>
            setRefreshToken((token) => token + 1)
          }
        />
      ) : null}

      <div
        role="tablist"
        aria-label="Nomination views"
        className="flex w-full max-w-md gap-1 rounded-xl border border-cream-200 bg-cream-50/70 p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'board'}
          onClick={() => handleTabChange('board')}
          className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'board'
              ? 'bg-white text-forest-900 shadow-sm ring-1 ring-cream-200'
              : 'text-ink-500 hover:text-forest-800'
          }`}
        >
          <LayoutGrid className="h-3.5 w-3.5" aria-hidden="true" />
          Approval board
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'register'}
          onClick={() => handleTabChange('register')}
          className={`flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
            activeTab === 'register'
              ? 'bg-white text-forest-900 shadow-sm ring-1 ring-cream-200'
              : 'text-ink-500 hover:text-forest-800'
          }`}
        >
          <ListFilter className="h-3.5 w-3.5" aria-hidden="true" />
          Register
        </button>
      </div>

      {notice ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs leading-5 text-emerald-900"
        >
          <BadgeCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>{notice}</p>
        </div>
      ) : null}

      <section
        className="ocms-card overflow-hidden"
        aria-labelledby="nomination-workspace"
      >
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2
              id="nomination-workspace"
              className="text-sm font-semibold text-forest-900"
            >
              {activeTab === 'board'
                ? 'Approval board'
                : 'Nomination register'}
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Loading nominations…'
                : data
                  ? `${data.total} nomination${data.total === 1 ? '' : 's'}${
                      activeFilters ? ' matching filters' : ''
                    }${loading ? ' · updating…' : ''}`
                  : 'Nomination register unavailable'}
            </p>
          </div>
          <div className="flex items-center gap-3">
            {boardTruncated ? (
              <p className="text-[11px] text-amber-700">
                Showing the first {data?.items.length}. Narrow the filters to
                see the rest.
              </p>
            ) : null}
            <button
              type="button"
              onClick={() => setRefreshToken((token) => token + 1)}
              className="ocms-btn-secondary px-3 py-1.5 text-xs"
              aria-label="Refresh nominations"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh
            </button>
          </div>
        </header>

        {listError ? (
          <div className="px-5 py-10 text-center" role="alert">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-forest-900">
              Unable to load nominations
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
        ) : data && data.total === 0 && !activeFilters ? (
          <EmptyState
            icon={UserRoundCheck}
            title="No nominations yet"
            description={
              canCreate
                ? 'Nominate an eligible officer against a published course to start the approval workflow.'
                : 'Once unit personnel administrators raise nominations, they will appear here for review and approval.'
            }
            action={
              canCreate ? (
                <button
                  type="button"
                  onClick={() => setNewNomination({ courseId })}
                  className="ocms-btn-primary"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  New nomination
                </button>
              ) : undefined
            }
          />
        ) : activeTab === 'board' ? (
          <div className="p-3">
            <NominationBoard
              items={data?.items ?? []}
              loading={loading}
              onSelect={(nomination) => setDetailId(nomination.id)}
            />
          </div>
        ) : (
          <>
            <NominationTable
              items={data?.items ?? []}
              loading={loading}
              onSelect={(nomination) => setDetailId(nomination.id)}
            />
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
          </>
        )}
      </section>

      {newNomination ? (
        <NewNominationDialog
          initialCourseId={newNomination.courseId}
          initialOfficerId={newNomination.officerId}
          onClose={() => setNewNomination(null)}
          onCreated={handleCreated}
        />
      ) : null}

      {overrideOpen ? (
        <OverrideInjectDialog
          initialCourseId={courseId}
          onClose={() => setOverrideOpen(false)}
          onInjected={handleInjected}
        />
      ) : null}

      {detailId ? (
        <NominationDetailDialog
          nominationId={detailId}
          canOverride={canOverride}
          onClose={() => setDetailId(null)}
          onUpdated={() => {
            setRefreshToken((token) => token + 1)
          }}
        />
      ) : null}
    </div>
  )
}
