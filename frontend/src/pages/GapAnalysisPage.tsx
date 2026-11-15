import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  LoaderCircle,
  RefreshCw,
  Search,
  SearchX,
  Settings2,
  TrendingUp,
  UserRoundCheck,
  UsersRound,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { BulkNominationDialog } from '@/components/gaps/BulkNominationDialog'
import { CareerRuleDialog } from '@/components/gaps/CareerRuleDialog'
import { useAuth } from '@/context/AuthContext'
import { formatDateTime } from '@/lib/format'
import { DEFAULT_MIN_MONTHS_OVERDUE, MAX_BULK_OFFICERS, gapsApi } from '@/lib/gaps'
import { personnelApi } from '@/lib/personnel'
import type {
  CareerGapRow,
  GapAnalysisResponse,
  GapCourseOption,
} from '@/types/gaps'
import type { Corps, Rank } from '@/types/personnel'

const PAGE_SIZE = 20

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

function overdueTone(months: number): string {
  if (months >= 12) {
    return 'bg-red-50 text-red-700 ring-red-200'
  }
  if (months >= 6) {
    return 'bg-amber-50 text-amber-700 ring-amber-200'
  }
  return 'bg-cream-100 text-ink-600 ring-cream-300'
}

export function GapAnalysisPage() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const rankId = searchParams.get('rank') ?? ''
  const courseId = searchParams.get('course') ?? ''
  const corpsId = searchParams.get('corps') ?? ''
  const intakeNumber = searchParams.get('intake') ?? ''
  const minOverdueParam = Number(
    searchParams.get('overdue') ?? DEFAULT_MIN_MONTHS_OVERDUE,
  )
  const minMonthsOverdue =
    Number.isFinite(minOverdueParam) && minOverdueParam >= 0
      ? Math.floor(minOverdueParam)
      : DEFAULT_MIN_MONTHS_OVERDUE
  const q = searchParams.get('q') ?? ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [searchInput, setSearchInput] = useState(q)
  const [data, setData] = useState<GapAnalysisResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)

  const [ranks, setRanks] = useState<Rank[]>([])
  const [corps, setCorps] = useState<Corps[]>([])
  const [courses, setCourses] = useState<GapCourseOption[]>([])
  const [referenceError, setReferenceError] = useState<string | null>(null)

  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set())
  const [bulkOpen, setBulkOpen] = useState(false)
  const [rulesOpen, setRulesOpen] = useState(false)

  const canNominate = user?.permissions.includes('nominations:create') ?? false
  const canManageRules = user?.permissions.includes('eligibility:manage') ?? false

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
    Promise.all([
      personnelApi.reference(controller.signal),
      gapsApi.courses('catalogue', controller.signal),
    ])
      .then(([reference, courseResponse]) => {
        setRanks(reference.ranks)
        setCorps(reference.corps)
        setCourses(courseResponse.items)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          errorMessage(requestError, 'Filter reference data could not be loaded.'),
        )
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError(null)
    gapsApi
      .analysis(
        {
          rank_id: rankId || undefined,
          course_id: courseId || undefined,
          corps_id: corpsId || undefined,
          intake_number: intakeNumber || undefined,
          q: q || undefined,
          min_months_overdue: minMonthsOverdue,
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
        setError(
          errorMessage(
            requestError,
            'The career gap analysis could not be completed.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [
    rankId,
    courseId,
    corpsId,
    intakeNumber,
    minMonthsOverdue,
    q,
    page,
    refreshToken,
    updateParams,
  ])

  useEffect(() => {
    setSelected(new Set())
  }, [rankId, courseId, corpsId, intakeNumber, minMonthsOverdue, q, page])

  const rows = useMemo(() => data?.items ?? [], [data])
  const selectedRows = useMemo(() => {
    const seen = new Set<string>()
    const picked: CareerGapRow[] = []
    for (const row of rows) {
      if (selected.has(row.officer.id) && !seen.has(row.officer.id)) {
        seen.add(row.officer.id)
        picked.push(row)
      }
    }
    return picked
  }, [rows, selected])

  const allSelected = rows.length > 0 && rows.every((row) => selected.has(row.officer.id))
  const atCap = selected.size >= MAX_BULK_OFFICERS

  function toggleOfficer(officerId: string) {
    setSelected((current) => {
      const next = new Set(current)
      if (next.has(officerId)) {
        next.delete(officerId)
      } else if (next.size < MAX_BULK_OFFICERS) {
        next.add(officerId)
      }
      return next
    })
  }

  function toggleAll() {
    setSelected(() => {
      if (allSelected) {
        return new Set()
      }
      return new Set(rows.map((row) => row.officer.id).slice(0, MAX_BULK_OFFICERS))
    })
  }

  function clearFilters() {
    setSearchInput('')
    setSearchParams(new URLSearchParams(), { replace: true })
  }

  const activeCount = [
    rankId,
    courseId,
    corpsId,
    intakeNumber,
    minMonthsOverdue > DEFAULT_MIN_MONTHS_OVERDUE ? 'overdue' : '',
    q,
  ].filter(Boolean).length

  const deepestGap = rows.reduce((maximum, row) => Math.max(maximum, row.months_overdue), 0)
  const topCourse = data?.by_course[0] ?? null

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Training operations"
        title="Career gap analysis"
        description="Officers who have exceeded the mandatory time in rank without completing the course their cohort requires."
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setRulesOpen(true)}
              className="ocms-btn-secondary"
            >
              <Settings2 className="h-4 w-4" aria-hidden="true" />
              Rulebook
            </button>
            <button
              type="button"
              onClick={() => setRefreshToken((token) => token + 1)}
              className="ocms-btn-secondary"
            >
              <RefreshCw className="h-4 w-4" aria-hidden="true" />
              Refresh
            </button>
          </div>
        }
      />

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Gap summary">
        {[
          {
            label: 'Overdue officers',
            value: data ? String(data.overdue_officers) : '—',
            hint: 'personnel with at least one missed course',
            icon: UsersRound,
          },
          {
            label: 'Gap instances',
            value: data ? String(data.total) : '—',
            hint: 'officer and rule matches',
            icon: ClipboardList,
          },
          {
            label: 'Deepest gap',
            value: data ? `${Math.max(deepestGap, 0)} mo` : '—',
            hint: 'worst overrun on this page',
            icon: AlertTriangle,
          },
          {
            label: 'Most affected course',
            value: topCourse ? topCourse.course_code : '—',
            hint: topCourse
              ? `${topCourse.officers} officer${topCourse.officers === 1 ? '' : 's'} overdue`
              : 'no course flagged',
            icon: BookOpen,
          },
        ].map((card) => (
          <div key={card.label} className="ocms-card p-4">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                {card.label}
              </p>
              <card.icon className="h-4 w-4 text-forest-700" aria-hidden="true" />
            </div>
            <p className="mt-1.5 font-display text-2xl font-semibold text-forest-900">
              {card.value}
            </p>
            <p className="mt-0.5 text-[11px] leading-4 text-ink-500">{card.hint}</p>
          </div>
        ))}
      </section>

      {data && data.cohorts.length > 0 ? (
        <section className="ocms-card p-4" aria-label="Cohorts with gaps">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-forest-700" aria-hidden="true" />
            <p className="text-xs font-semibold text-forest-900">
              Cohorts carrying the largest gaps
            </p>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
            {data.cohorts.slice(0, 4).map((cohort) => (
              <button
                key={`${cohort.rank_id}-${cohort.intake_number}`}
                type="button"
                onClick={() =>
                  updateParams({
                    rank: cohort.rank_id,
                    intake: cohort.intake_number,
                    page: null,
                  })
                }
                className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2 text-left transition-colors hover:border-gold-400"
              >
                <p className="text-[11px] font-semibold text-forest-900">
                  {cohort.rank_title} · Intake {cohort.intake_number}
                </p>
                <p className="mt-0.5 text-[11px] text-ink-500">
                  {cohort.officers} officer{cohort.officers === 1 ? '' : 's'} ·{' '}
                  {cohort.gaps} gap{cohort.gaps === 1 ? '' : 's'}
                </p>
              </button>
            ))}
          </div>
        </section>
      ) : null}

      {referenceError ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-5 text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>Filter options may be incomplete. {referenceError}</p>
        </div>
      ) : null}

      <section className="ocms-card p-4" aria-label="Gap filters">
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-6">
          <div>
            <label htmlFor="gap-rank" className="ocms-label">
              Rank
            </label>
            <select
              id="gap-rank"
              value={rankId}
              onChange={(event) => updateParams({ rank: event.target.value })}
              className="ocms-input"
            >
              <option value="">All ranks</option>
              {ranks.map((rank) => (
                <option key={rank.id} value={rank.id}>
                  {rank.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="gap-course" className="ocms-label">
              Missed course
            </label>
            <select
              id="gap-course"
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
          <div>
            <label htmlFor="gap-corps" className="ocms-label">
              Corps
            </label>
            <select
              id="gap-corps"
              value={corpsId}
              onChange={(event) => updateParams({ corps: event.target.value })}
              className="ocms-input"
            >
              <option value="">All corps</option>
              {corps.map((corpsEntry) => (
                <option key={corpsEntry.id} value={corpsEntry.id}>
                  {corpsEntry.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="gap-intake" className="ocms-label">
              Intake
            </label>
            <input
              id="gap-intake"
              value={intakeNumber}
              onChange={(event) => updateParams({ intake: event.target.value })}
              placeholder="e.g. 64 Regular"
              maxLength={50}
              className="ocms-input"
            />
          </div>
          <div>
            <label htmlFor="gap-overdue" className="ocms-label">
              Min. months overdue
            </label>
            <input
              id="gap-overdue"
              type="number"
              min={0}
              max={120}
              value={minMonthsOverdue}
              onChange={(event) =>
                updateParams({
                  overdue:
                    event.target.value === ''
                      ? null
                      : String(Math.max(0, Number(event.target.value))),
                })
              }
              className="ocms-input"
            />
          </div>
          <div>
            <label htmlFor="gap-search" className="ocms-label">
              Search
            </label>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-500"
                aria-hidden="true"
              />
              <input
                id="gap-search"
                type="search"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                placeholder="Name or service number"
                className="ocms-input w-full pl-8"
              />
            </div>
          </div>
        </div>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
          <p className="text-[11px] text-ink-500">
            {data
              ? `${data.total} gap${data.total === 1 ? '' : 's'} across ${data.overdue_officers} officer${data.overdue_officers === 1 ? '' : 's'}${data.generated_at ? ` · calculated ${formatDateTime(data.generated_at)}` : ''}`
              : 'Calculating gaps…'}
          </p>
          {activeCount > 0 ? (
            <button
              type="button"
              onClick={clearFilters}
              className="ocms-btn-secondary px-3 py-1.5 text-xs"
            >
              Clear filters
            </button>
          ) : null}
        </div>
      </section>

      <section className="ocms-card overflow-hidden" aria-labelledby="overdue-officers">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2 id="overdue-officers" className="text-sm font-semibold text-forest-900">
              Overdue officers
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Running the progression analysis…'
                : data
                  ? `Page ${data.page} of ${Math.max(data.pages, 1)}${loading ? ' · updating…' : ''}`
                  : 'Analysis unavailable'}
            </p>
          </div>
          {selected.size > 0 ? (
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-[11px] font-semibold text-forest-900">
                {selected.size} officer{selected.size === 1 ? '' : 's'} selected
              </p>
              <button
                type="button"
                onClick={() => setSelected(new Set())}
                className="ocms-btn-secondary px-3 py-1.5 text-xs"
              >
                Clear
              </button>
              <button
                type="button"
                onClick={() => setBulkOpen(true)}
                disabled={!canNominate}
                title={canNominate ? undefined : 'Requires the nominations:create permission'}
                className="ocms-btn-primary px-3 py-1.5 text-xs"
              >
                <UserRoundCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Add to nomination pool
              </button>
            </div>
          ) : null}
        </header>

        {error ? (
          <div className="px-5 py-10 text-center" role="alert">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="mt-4 text-sm font-semibold text-forest-900">
              Unable to run the gap analysis
            </h3>
            <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">{error}</p>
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
          <p
            role="status"
            className="flex items-center justify-center gap-2 px-5 py-12 text-xs text-ink-500"
          >
            <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            Screening every rank cohort against the mandatory course rules…
          </p>
        ) : data && data.items.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-cream-200 text-left">
              <thead className="bg-cream-50/70">
                <tr className="text-[10px] uppercase tracking-[0.12em] text-ink-500">
                  <th scope="col" className="w-10 px-4 py-2.5">
                    <input
                      type="checkbox"
                      checked={allSelected}
                      onChange={toggleAll}
                      aria-label="Select every officer on this page"
                      className="h-3.5 w-3.5 accent-forest-800"
                    />
                  </th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">
                    Officer
                  </th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">
                    Cohort
                  </th>
                  <th scope="col" className="px-3 py-2.5 font-semibold">
                    Missed course
                  </th>
                  <th scope="col" className="px-3 py-2.5 text-right font-semibold">
                    Time in rank
                  </th>
                  <th scope="col" className="px-3 py-2.5 text-right font-semibold">
                    Limit
                  </th>
                  <th scope="col" className="px-3 py-2.5 text-right font-semibold">
                    Overdue
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-cream-200">
                {data.items.map((row) => {
                  const checked = selected.has(row.officer.id)
                  const disabled = !checked && atCap
                  return (
                    <tr
                      key={`${row.officer.id}-${row.rule_id}`}
                      className={checked ? 'bg-cream-50/70' : 'bg-white'}
                    >
                      <td className="px-4 py-3 align-top">
                        <input
                          type="checkbox"
                          checked={checked}
                          disabled={disabled}
                          onChange={() => toggleOfficer(row.officer.id)}
                          aria-label={`Select ${row.officer.full_name} for the nomination pool`}
                          className="h-3.5 w-3.5 accent-forest-800"
                        />
                      </td>
                      <td className="px-3 py-3 align-top">
                        <p className="text-xs font-semibold text-forest-900">
                          {row.officer.rank.abbreviation} {row.officer.full_name}
                        </p>
                        <p className="text-[11px] text-ink-500">
                          {row.officer.service_number} · {row.officer.corps.code}
                        </p>
                      </td>
                      <td className="px-3 py-3 align-top text-[11px] text-ink-600">
                        {row.cohort_label}
                      </td>
                      <td className="px-3 py-3 align-top">
                        <p className="text-[11px] font-semibold text-forest-900">
                          {row.course.code}
                        </p>
                        <p className="text-[11px] text-ink-500">{row.course.title}</p>
                      </td>
                      <td className="px-3 py-3 text-right align-top text-xs text-ink-600">
                        {row.months_in_rank} mo
                      </td>
                      <td className="px-3 py-3 text-right align-top text-xs text-ink-600">
                        {row.max_time_in_rank_months} mo
                      </td>
                      <td className="px-3 py-3 text-right align-top">
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${overdueTone(row.months_overdue)}`}
                        >
                          +{row.months_overdue} mo
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : activeCount > 0 ? (
          <EmptyState
            icon={SearchX}
            title="No officers match these filters"
            description="Adjust the rank, course, corps, intake, or overdue threshold to widen the analysis."
            action={
              <button type="button" onClick={clearFilters} className="ocms-btn-secondary">
                Clear all filters
              </button>
            }
          />
        ) : (
          <EmptyState
            icon={UserRoundCheck}
            title="Every cohort is on track"
            description="No active officer has exceeded the tenure limit of a mandatory course. Review the rulebook to confirm the progression rules are current."
            action={
              <button
                type="button"
                onClick={() => setRulesOpen(true)}
                className="ocms-btn-secondary"
              >
                <Settings2 className="h-4 w-4" aria-hidden="true" />
                Review rulebook
              </button>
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
                onClick={() => updateParams({ page: String(page - 1) }, true)}
                disabled={page <= 1 || loading}
                className="ocms-btn-secondary px-3 py-1.5 text-xs"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Previous
              </button>
              <button
                type="button"
                onClick={() => updateParams({ page: String(page + 1) }, true)}
                disabled={page >= data.pages || loading}
                className="ocms-btn-secondary px-3 py-1.5 text-xs"
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </footer>
        ) : null}
      </section>

      <p className="flex items-start gap-1.5 text-[11px] leading-4 text-ink-500">
        <ClipboardList className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        A gap clears automatically once a completed course record exists or an
        active nomination is in the pipeline. Time in rank is derived from the last
        promotion, then rank history, then the commissioning date.
      </p>

      {bulkOpen && selectedRows.length > 0 ? (
        <BulkNominationDialog
          rows={selectedRows}
          onClose={() => setBulkOpen(false)}
          onCompleted={() => {
            setBulkOpen(false)
            setSelected(new Set())
            setRefreshToken((token) => token + 1)
          }}
        />
      ) : null}

      {rulesOpen ? (
        <CareerRuleDialog
          canManage={canManageRules}
          onClose={() => setRulesOpen(false)}
          onSaved={() => setRefreshToken((token) => token + 1)}
        />
      ) : null}
    </div>
  )
}
