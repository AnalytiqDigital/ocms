import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  ClipboardList,
  Eye,
  MessageSquareText,
  RefreshCw,
  Search,
  Send,
  X,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { FeedbackStatusBadge } from '@/components/assessment/AssessmentBadges'
import { FeedbackDetailDialog } from '@/components/feedback/FeedbackDetailDialog'
import { useAuth } from '@/context/AuthContext'
import { ApiError } from '@/lib/api'
import { feedbackApi } from '@/lib/assessment'
import { formatDateTime } from '@/lib/format'
import type {
  FeedbackListResponse,
  FeedbackResponseStatus,
} from '@/types/assessment'

const PAGE_SIZE = 20
const STATUS_VALUES: FeedbackResponseStatus[] = [
  'submitted',
  'under_review',
  'published',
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

export function FeedbackAssessmentsPage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('feedback:manage') ?? false
  const canPublish = user?.permissions.includes('feedback:publish') ?? false

  const [searchParams, setSearchParams] = useSearchParams()

  const statusParam = searchParams.get('status') ?? ''
  const status: FeedbackResponseStatus | '' = STATUS_VALUES.includes(
    statusParam as FeedbackResponseStatus,
  )
    ? (statusParam as FeedbackResponseStatus)
    : ''
  const q = searchParams.get('q') ?? ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [data, setData] = useState<FeedbackListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)
  const [searchInput, setSearchInput] = useState(q)
  const [openId, setOpenId] = useState<string | null>(null)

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
    setLoading(true)
    setListError(null)
    feedbackApi
      .list(
        {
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
          errorMessage(
            requestError,
            'The feedback review queue could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [status, q, page, refreshToken, updateParams])

  const summary = data?.summary ?? {
    total: 0,
    submitted: 0,
    under_review: 0,
    published: 0,
  }

  const summaryCards = useMemo(
    () => [
      {
        key: '' as const,
        label: 'All submissions',
        value: summary.total,
        icon: MessageSquareText,
        tone: 'text-forest-700',
      },
      {
        key: 'submitted' as const,
        label: 'Awaiting review',
        value: summary.submitted,
        icon: ClipboardCheck,
        tone: 'text-amber-700',
      },
      {
        key: 'under_review' as const,
        label: 'Under review',
        value: summary.under_review,
        icon: Eye,
        tone: 'text-sky-700',
      },
      {
        key: 'published' as const,
        label: 'Published',
        value: summary.published,
        icon: Send,
        tone: 'text-emerald-700',
      },
    ],
    [summary.total, summary.submitted, summary.under_review, summary.published],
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

  function handleStatusChange(next: FeedbackResponseStatus | '') {
    updateParams({ status: next || null })
  }

  function clearFilters() {
    setSearchInput('')
    updateParams({ status: null, q: null })
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Training operations"
        title="Feedback & assessments"
        description="Participant feedback from completed courses lands here for administrative review. Every submission must be reviewed and published explicitly; nothing is released automatically."
        actions={
          <Link
            to="/attendance"
            className="ocms-btn-secondary inline-flex items-center gap-2"
          >
            <ClipboardList className="h-4 w-4" aria-hidden="true" />
            Attendance register
          </Link>
        }
      />

      <section
        className="grid grid-cols-2 gap-2 sm:grid-cols-4"
        aria-label="Feedback review summary"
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
              className={`ocms-card flex flex-col gap-1 px-4 py-3 text-left transition-colors ${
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
        aria-labelledby="feedback-queue"
      >
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2
              id="feedback-queue"
              className="text-sm font-semibold text-forest-900"
            >
              Review queue
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Loading submissions…'
                : data
                  ? `${data.total} submission${data.total === 1 ? '' : 's'} in this view${
                      loading ? ' · updating…' : ''
                    }`
                  : 'Loading submissions…'}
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
                placeholder="Search officer or course"
                aria-label="Search feedback submissions"
                className="ocms-input w-full py-2 pl-8 pr-8 text-xs sm:w-64"
              />
              {searchInput ? (
                <button
                  type="button"
                  onClick={() => {
                    setSearchInput('')
                    updateParams({ q: null })
                  }}
                  aria-label="Clear feedback search"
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
              Unable to load the review queue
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
            Loading submissions…
          </div>
        ) : data === null || data.items.length === 0 ? (
          <EmptyState
            icon={activeFilters ? Search : MessageSquareText}
            title={
              activeFilters
                ? 'No submissions match this view'
                : 'No feedback submitted yet'
            }
            description={
              activeFilters
                ? 'Adjust the status filter or search term to widen the queue.'
                : 'Officers receive a secure feedback link when their course is marked completed. Submissions appear here for review.'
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
              ) : (
                <Link to="/attendance" className="ocms-btn-primary">
                  <ClipboardList className="h-4 w-4" aria-hidden="true" />
                  Open attendance register
                </Link>
              )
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
                    Course
                  </th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">
                    Submitted
                  </th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">
                    Status
                  </th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">
                    Review
                  </th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">
                    Publication
                  </th>
                  <th scope="col" className="px-5 py-2.5 font-semibold">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-cream-200 bg-white">
                {data.items.map((response, index) => (
                  <tr key={response.id} className="hover:bg-cream-50/60">
                    <td className="px-5 py-3 text-ink-500">
                      {(data.page - 1) * data.page_size + index + 1}
                    </td>
                    <td className="px-3 py-3">
                      <Link
                        to={`/officers/${response.officer.id}`}
                        className="font-semibold text-forest-900 hover:text-forest-700"
                      >
                        {response.officer.rank.abbreviation}{' '}
                        {response.officer.full_name}
                      </Link>
                      <p className="text-[11px] text-ink-500">
                        {response.officer.service_number}
                      </p>
                    </td>
                    <td className="px-3 py-3">
                      <p className="font-medium text-forest-900">
                        {response.course.code}
                      </p>
                      <p className="text-[11px] text-ink-500">
                        {response.course.title}
                      </p>
                    </td>
                    <td className="px-3 py-3 text-ink-600">
                      {formatDateTime(response.submitted_at)}
                    </td>
                    <td className="px-3 py-3">
                      <FeedbackStatusBadge status={response.status} />
                    </td>
                    <td className="px-3 py-3 text-[11px] text-ink-600">
                      {response.reviewed_by ? (
                        <>
                          {response.reviewed_by}
                          <span className="block text-ink-500">
                            {response.reviewed_at
                              ? formatDateTime(response.reviewed_at)
                              : 'In progress'}
                          </span>
                        </>
                      ) : (
                        <span className="text-ink-500">Not started</span>
                      )}
                    </td>
                    <td className="px-3 py-3 text-[11px] text-ink-600">
                      {response.published_by ? (
                        <>
                          {response.published_by}
                          <span className="block text-ink-500">
                            {response.published_at
                              ? formatDateTime(response.published_at)
                              : ''}
                          </span>
                        </>
                      ) : (
                        <span className="text-ink-500">Not published</span>
                      )}
                    </td>
                    <td className="px-5 py-3">
                      <button
                        type="button"
                        onClick={() => setOpenId(response.id)}
                        className="ocms-btn-secondary px-2.5 py-1 text-[11px]"
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        {canManage && response.status !== 'published'
                          ? 'Review'
                          : 'View'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data && data.pages > 1 ? (
          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-cream-200 bg-cream-50/60 px-5 py-3">
            <p className="text-xs text-ink-500">
              Showing {firstRow}–{lastRow} of {data.total} · Page {data.page} of{' '}
              {data.pages}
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

      {openId ? (
        <FeedbackDetailDialog
          responseId={openId}
          canManage={canManage}
          canPublish={canPublish}
          onClose={() => setOpenId(null)}
          onChanged={() => setRefreshToken((token) => token + 1)}
        />
      ) : null}
    </div>
  )
}
