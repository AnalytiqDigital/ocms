import { useEffect, useState } from 'react'
import {
  AlertCircle,
  LoaderCircle,
  RefreshCw,
  UserRoundCheck,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { BulkNominationDialog } from '@/components/gaps/BulkNominationDialog'
import { ApiError } from '@/lib/api'
import { MAX_BULK_OFFICERS } from '@/lib/gaps'
import { nominationsApi } from '@/lib/nominations'
import type { CourseSummary } from '@/types/courses'
import type { CourseEligibilityEvaluation } from '@/types/eligibility'

const PAGE_SIZE = 10

interface EligibleNominationCandidatesProps {
  course: CourseSummary | null
  refreshToken: number
  onNominate: (courseId: string, officerId: string) => void
  onBulkCompleted: () => void
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message
  }
  return error instanceof Error ? error.message : fallback
}

export function EligibleNominationCandidates({
  course,
  refreshToken,
  onNominate,
  onBulkCompleted,
}: EligibleNominationCandidatesProps) {
  const [items, setItems] = useState<CourseEligibilityEvaluation[]>([])
  const [loading, setLoading] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(0)
  const [retryToken, setRetryToken] = useState(0)
  const [nominationWindowOpen, setNominationWindowOpen] = useState(false)
  const [selectedIds, setSelectedIds] = useState<ReadonlySet<string>>(
    new Set(),
  )
  const [bulkOpen, setBulkOpen] = useState(false)
  const canNominate = course !== null && nominationWindowOpen
  const selectedOfficers = items.filter((evaluation) =>
    selectedIds.has(evaluation.officer.id),
  )
  const allOnPageSelected =
    items.length > 0 &&
    items.every((evaluation) => selectedIds.has(evaluation.officer.id))
  const selectionAtLimit = selectedIds.size >= MAX_BULK_OFFICERS

  useEffect(() => {
    setItems([])
    setSelectedIds(new Set())
    setTotal(0)
    setPage(1)
    setPages(0)
    setNominationWindowOpen(false)
    setError(null)
    if (!course) {
      setLoading(false)
      return
    }

    const controller = new AbortController()
    setLoading(true)
    nominationsApi
      .refreshEligibleOfficers(course.id, controller.signal)
      .then(() =>
        nominationsApi.eligibleOfficers(
          course.id,
          { page: 1, page_size: PAGE_SIZE },
          controller.signal,
        ),
      )
      .then((response) => {
        setItems(response.items)
        setTotal(response.total)
        setPage(response.page)
        setPages(response.pages)
        setNominationWindowOpen(response.nomination_open)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setError(
          errorMessage(
            requestError,
            'Eligible officers could not be loaded for this course.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [course?.id, refreshToken, retryToken])

  function toggleOfficer(officerId: string) {
    setSelectedIds((current) => {
      const next = new Set(current)
      if (next.has(officerId)) {
        next.delete(officerId)
      } else if (next.size < MAX_BULK_OFFICERS) {
        next.add(officerId)
      }
      return next
    })
  }

  function toggleCurrentPage() {
    setSelectedIds((current) => {
      const next = new Set(current)
      if (allOnPageSelected) {
        for (const evaluation of items) {
          next.delete(evaluation.officer.id)
        }
      } else {
        for (const evaluation of items) {
          if (next.size >= MAX_BULK_OFFICERS) break
          next.add(evaluation.officer.id)
        }
      }
      return next
    })
  }

  async function loadMore() {
    if (!course || loadingMore || page >= pages) return
    setLoadingMore(true)
    setError(null)
    try {
      const response = await nominationsApi.eligibleOfficers(
        course.id,
        { page: page + 1, page_size: PAGE_SIZE },
      )
      setItems((current) => [...current, ...response.items])
      setTotal(response.total)
      setPage(response.page)
      setPages(response.pages)
    } catch (requestError: unknown) {
      if (isAbortError(requestError)) return
      setError(
        errorMessage(
          requestError,
          'More eligible officers could not be loaded.',
        ),
      )
    } finally {
      setLoadingMore(false)
    }
  }

  return (
    <section
      className="ocms-card overflow-hidden"
      aria-labelledby="eligible-nomination-candidates"
    >
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
        <div>
          <h2
            id="eligible-nomination-candidates"
            className="text-sm font-semibold text-forest-900"
          >
            Eligible officers to nominate
          </h2>
          <p className="mt-0.5 text-xs text-ink-500">
            {course
              ? `${course.code} · ${total} eligible officer${total === 1 ? '' : 's'} without an active nomination. Nominating submits the candidate to the audited approval workflow.`
              : 'Choose a course above to see its current eligible officers.'}
          </p>
        </div>
        {course ? (
          <div className="flex flex-wrap items-center gap-2">
            {selectedIds.size > 0 ? (
              <>
                <span className="text-[11px] text-ink-500">
                  {selectedIds.size} selected
                  {selectionAtLimit ? ` · limit ${MAX_BULK_OFFICERS}` : ''}
                </span>
                <button
                  type="button"
                  onClick={() => setBulkOpen(true)}
                  disabled={!canNominate || loading}
                  className="ocms-btn-primary px-3 py-1.5 text-xs"
                >
                  <UserRoundCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Bulk nominate
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedIds(new Set())}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  Clear selection
                </button>
              </>
            ) : null}
            <button
              type="button"
              onClick={() => setRetryToken((token) => token + 1)}
              disabled={loading}
              className="ocms-btn-secondary px-3 py-1.5 text-xs"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh eligibility
            </button>
          </div>
        ) : null}
      </header>

      {!course ? (
        <p className="px-5 py-6 text-xs leading-5 text-ink-600">
          Select a course in the Course filter above. The system refreshes its
          eligibility assessment and lists eligible officers here.
        </p>
      ) : error ? (
        <div className="flex flex-wrap items-start justify-between gap-3 px-5 py-5" role="alert">
          <p className="flex items-start gap-2 text-xs leading-5 text-red-800">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {error}
          </p>
          <button
            type="button"
            onClick={() => setRetryToken((token) => token + 1)}
            className="ocms-btn-secondary px-3 py-1.5 text-xs"
          >
            Retry
          </button>
        </div>
      ) : loading ? (
        <p className="flex items-center gap-2 px-5 py-8 text-xs text-ink-500" role="status">
          <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
          Refreshing eligibility and loading candidates…
        </p>
      ) : items.length === 0 ? (
        <div className="px-5 py-4">
          <EmptyState
            icon={UserRoundCheck}
            compact
            title="No eligible officers available"
            description="No active, eligible officers are currently available to nominate for this course."
          />
        </div>
      ) : (
        <>
          <div className="flex items-center gap-2 border-b border-cream-200 bg-cream-50/60 px-5 py-2.5">
            <input
              type="checkbox"
              checked={allOnPageSelected}
              onChange={toggleCurrentPage}
              aria-label="Select all eligible officers on this page"
              disabled={!canNominate || (!allOnPageSelected && selectionAtLimit)}
              className="h-3.5 w-3.5 accent-forest-800"
            />
            <p className="text-[11px] text-ink-500">
              Select officers individually or select this page for bulk nomination
              (up to {MAX_BULK_OFFICERS}).
            </p>
          </div>
          <ul className="divide-y divide-cream-200">
            {items.map((evaluation) => (
              <li
                key={evaluation.officer.id}
                className="flex flex-wrap items-center gap-3 px-5 py-3"
              >
                <input
                  type="checkbox"
                  checked={selectedIds.has(evaluation.officer.id)}
                  onChange={() => toggleOfficer(evaluation.officer.id)}
                  aria-label={`Select ${evaluation.officer.full_name} for bulk nomination`}
                  disabled={
                    !canNominate ||
                    (!selectedIds.has(evaluation.officer.id) &&
                      selectionAtLimit)
                  }
                  className="h-3.5 w-3.5 shrink-0 accent-forest-800"
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-semibold text-forest-900">
                    {evaluation.officer.rank.abbreviation}{' '}
                    {evaluation.officer.full_name}
                  </p>
                  <p className="mt-0.5 text-[11px] text-ink-500">
                    {evaluation.officer.service_number} ·{' '}
                    {evaluation.officer.corps.name}
                  </p>
                </div>
                <EligibilityCategoryBadge category={evaluation.category} />
                {canNominate ? (
                  <button
                    type="button"
                    onClick={() =>
                      onNominate(course.id, evaluation.officer.id)
                    }
                    className="ocms-btn-primary px-3 py-1.5 text-xs"
                  >
                    <UserRoundCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Nominate
                  </button>
                ) : (
                  <span className="text-[11px] font-medium text-ink-500">
                    Nomination window closed
                  </span>
                )}
              </li>
            ))}
          </ul>
          {page < pages ? (
            <footer className="flex items-center justify-between gap-3 border-t border-cream-200 px-5 py-3">
              <p className="text-[11px] text-ink-500">
                Showing {items.length} of {total} eligible officers
                {selectedIds.size > 0 ? ` · ${selectedIds.size} selected` : ''}.
              </p>
              <button
                type="button"
                onClick={loadMore}
                disabled={loadingMore}
                className="ocms-btn-secondary px-3 py-1.5 text-xs"
              >
                {loadingMore ? (
                  <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : null}
                Load more
              </button>
            </footer>
          ) : null}
        </>
      )}
      {bulkOpen && course && selectedOfficers.length > 0 ? (
        <BulkNominationDialog
          eligibleOfficers={selectedOfficers}
          initialCourseId={course.id}
          submitImmediately
          onClose={() => setBulkOpen(false)}
          onCompleted={() => {
            setBulkOpen(false)
            setSelectedIds(new Set())
            onBulkCompleted()
          }}
        />
      ) : null}
    </section>
  )
}
