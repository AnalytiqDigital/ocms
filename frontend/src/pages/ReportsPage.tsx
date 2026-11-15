import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  AlertCircle,
  BarChart3,
  Building2,
  FileSpreadsheet,
  FileText,
  GraduationCap,
  Medal,
  RefreshCw,
  TrendingUp,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { useAuth } from '@/context/AuthContext'
import { ApiError, downloadFile } from '@/lib/api'
import { COURSE_STATUS_LABELS, COURSE_STATUS_TONES } from '@/lib/courses'
import { formatDateTime, formatServiceDate } from '@/lib/format'
import { reportsApi } from '@/lib/reports'
import type {
  CompletionReport,
  CorpsReport,
  ReportsSummary,
  RankReport,
} from '@/types/reports'

interface ReportBundle {
  ranks: RankReport
  corps: CorpsReport
  completion: CompletionReport
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function formatPercent(value: number): string {
  return `${value.toFixed(1)}%`
}

function SummaryCard({
  label,
  value,
  detail,
  icon: Icon,
}: {
  label: string
  value: string
  detail: string
  icon: LucideIcon
}) {
  return (
    <article className="ocms-card p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-ink-600">{label}</p>
          <p className="mt-2 font-display text-4xl font-semibold leading-none text-forest-900">
            {value}
          </p>
          <p className="mt-2 text-[11px] leading-4 text-ink-500">{detail}</p>
        </div>
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-forest-800 text-gold-400">
          <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
        </div>
      </div>
    </article>
  )
}

function SummaryCards({ summary }: { summary: ReportsSummary }) {
  return (
    <section aria-label="Reporting summary">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <SummaryCard
          label="Active officers"
          value={summary.active_officers.toLocaleString()}
          detail="Officers on the current establishment"
          icon={UsersRound}
        />
        <SummaryCard
          label="Courses tracked"
          value={summary.courses.toLocaleString()}
          detail="Courses with a completion measurement"
          icon={GraduationCap}
        />
        <SummaryCard
          label="Roster placements"
          value={summary.roster_count.toLocaleString()}
          detail={`${summary.completed_count.toLocaleString()} completed on record`}
          icon={BarChart3}
        />
        <SummaryCard
          label="Completion rate"
          value={formatPercent(summary.completion_rate)}
          detail="Completed placements across all courses"
          icon={TrendingUp}
        />
      </div>
    </section>
  )
}

function ReportShell({
  id,
  title,
  description,
  canExport,
  busyFormat,
  disabled,
  onExport,
  children,
}: {
  id: string
  title: string
  description: string
  canExport: boolean
  busyFormat: 'csv' | 'pdf' | null
  disabled: boolean
  onExport: (format: 'csv' | 'pdf') => void
  children: ReactNode
}) {
  return (
    <section className="ocms-card overflow-hidden" aria-labelledby={id}>
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
        <div>
          <h2 id={id} className="text-sm font-semibold text-forest-900">
            {title}
          </h2>
          <p className="mt-0.5 text-xs text-ink-500">{description}</p>
        </div>
        {canExport ? (
          <div className="flex items-center gap-2">
            {(['csv', 'pdf'] as const).map((format) => {
              const Icon = format === 'csv' ? FileSpreadsheet : FileText
              return (
                <button
                  key={format}
                  type="button"
                  onClick={() => onExport(format)}
                  disabled={disabled || busyFormat !== null}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  {busyFormat === format ? (
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  {format.toUpperCase()}
                </button>
              )
            })}
          </div>
        ) : null}
      </header>
      {children}
    </section>
  )
}

function CountBar({ value, max }: { value: number; max: number }) {
  const width = max > 0 ? Math.max(2, Math.round((value / max) * 100)) : 0
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-cream-100">
      <div
        className="h-full rounded-full bg-forest-600"
        style={{ width: `${width}%` }}
      />
    </div>
  )
}

export function ReportsPage() {
  const { user } = useAuth()
  const [bundle, setBundle] = useState<ReportBundle | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)
  const [exporting, setExporting] = useState<string | null>(null)
  const [exportError, setExportError] = useState<string | null>(null)

  const canExport = user?.permissions.includes('reports:export') ?? false

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError(null)
    Promise.all([
      reportsApi.officersByRank(controller.signal),
      reportsApi.officersByCorps(controller.signal),
      reportsApi.courseCompletion(controller.signal),
    ])
      .then(([ranks, corps, completion]) => {
        setBundle({ ranks, corps, completion })
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setError(
          requestError instanceof Error
            ? requestError.message
            : 'The reports could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [refreshToken])

  const rankMax = useMemo(
    () =>
      bundle
        ? bundle.ranks.items.reduce(
            (max, row) => Math.max(max, row.officer_count),
            0,
          )
        : 0,
    [bundle],
  )

  const corpsMax = useMemo(
    () =>
      bundle
        ? bundle.corps.items.reduce(
            (max, row) => Math.max(max, row.officer_count),
            0,
          )
        : 0,
    [bundle],
  )

  const refresh = useCallback(() => {
    setRefreshToken((token) => token + 1)
  }, [])

  async function runExport(
    key: string,
    path: string,
    fallbackName: string,
  ) {
    setExporting(key)
    setExportError(null)
    try {
      await downloadFile(path, fallbackName)
    } catch (requestError) {
      setExportError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The export could not be downloaded. Please try again.',
      )
    } finally {
      setExporting(null)
    }
  }

  function exportFor(
    key: string,
    format: 'csv' | 'pdf',
    path: string,
    base: string,
  ) {
    void runExport(key, path, `${base}.${format}`)
  }

  const generatedAt = bundle?.completion.summary.generated_at ?? null

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Management reporting"
        title="Reports & analytics"
        description="Establishment strength by rank and corps, course completion performance, and controlled CSV or PDF exports for command briefings and statutory returns."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {generatedAt ? (
              <p className="text-[11px] text-ink-500">
                Generated {formatDateTime(generatedAt)}
              </p>
            ) : null}
            <button
              type="button"
              onClick={refresh}
              disabled={loading}
              className="ocms-btn-secondary px-3 py-1.5 text-xs"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`}
                aria-hidden="true"
              />
              Refresh
            </button>
          </div>
        }
      />

      {exportError ? (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
        >
          <p className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {exportError}
          </p>
          <button
            type="button"
            onClick={() => setExportError(null)}
            className="text-red-700 hover:text-red-950"
            aria-label="Dismiss export error"
          >
            <span aria-hidden="true">×</span>
          </button>
        </div>
      ) : null}

      {error ? (
        <section className="ocms-card px-5 py-10 text-center" role="alert">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-4 text-sm font-semibold text-forest-900">
            Unable to load reports
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
            {error}
          </p>
          <button type="button" onClick={refresh} className="ocms-btn-secondary mt-4">
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Retry
          </button>
        </section>
      ) : loading && bundle === null ? (
        <div className="space-y-4" aria-hidden="true">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((slot) => (
              <div key={slot} className="h-28 animate-pulse rounded-xl bg-cream-100" />
            ))}
          </div>
          <div className="h-64 animate-pulse rounded-xl bg-cream-100" />
        </div>
      ) : bundle ? (
        <>
          <SummaryCards summary={bundle.completion.summary} />

          <div className="grid gap-4 xl:grid-cols-2">
            <ReportShell
              id="report-rank"
              title="Officers by rank"
              description="Active establishment strength in order of rank precedence"
              canExport={canExport}
              busyFormat={
                exporting === 'rank-csv'
                  ? 'csv'
                  : exporting === 'rank-pdf'
                    ? 'pdf'
                    : null
              }
              disabled={exporting !== null}
              onExport={(format) =>
                exportFor(
                  `rank-${format}`,
                  format,
                  reportsApi.exportPath.officersByRank(format),
                  'officers-by-rank',
                )
              }
            >
              {bundle.ranks.items.length === 0 ? (
                <EmptyState
                  compact
                  icon={Medal}
                  title="No rank data"
                  description="Active officers will be counted by rank once personnel records are available."
                />
              ) : (
                <table className="min-w-full divide-y divide-cream-200 text-left">
                  <thead className="bg-cream-50/70">
                    <tr>
                      <th scope="col" className="px-5 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Rank
                      </th>
                      <th scope="col" className="px-3 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Distribution
                      </th>
                      <th scope="col" className="px-5 py-2.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Officers
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-cream-200">
                    {bundle.ranks.items.map((row) => (
                      <tr key={row.rank_id}>
                        <td className="whitespace-nowrap px-5 py-2.5 text-xs font-medium text-forest-900">
                          {row.rank}
                          <span className="ml-2 font-mono text-[10px] text-ink-500">
                            {row.abbreviation}
                          </span>
                        </td>
                        <td className="w-1/2 px-3 py-2.5">
                          <CountBar value={row.officer_count} max={rankMax} />
                        </td>
                        <td className="px-5 py-2.5 text-right text-xs font-semibold tabular-nums text-forest-800">
                          {row.officer_count}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr className="bg-cream-50/60">
                      <td className="px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">
                        Total
                      </td>
                      <td />
                      <td className="px-5 py-2.5 text-right text-xs font-semibold tabular-nums text-forest-900">
                        {bundle.ranks.total_officers}
                      </td>
                    </tr>
                  </tfoot>
                </table>
              )}
            </ReportShell>

            <ReportShell
              id="report-corps"
              title="Officers by corps"
              description="Active officers grouped by corps or service arm"
              canExport={canExport}
              busyFormat={
                exporting === 'corps-csv'
                  ? 'csv'
                  : exporting === 'corps-pdf'
                    ? 'pdf'
                    : null
              }
              disabled={exporting !== null}
              onExport={(format) =>
                exportFor(
                  `corps-${format}`,
                  format,
                  reportsApi.exportPath.officersByCorps(format),
                  'officers-by-corps',
                )
              }
            >
              {bundle.corps.items.length === 0 ? (
                <EmptyState
                  compact
                  icon={Building2}
                  title="No corps data"
                  description="Active officers will be grouped by corps once personnel records are available."
                />
              ) : (
                <table className="min-w-full divide-y divide-cream-200 text-left">
                  <thead className="bg-cream-50/70">
                    <tr>
                      <th scope="col" className="px-5 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Corps
                      </th>
                      <th scope="col" className="px-3 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Distribution
                      </th>
                      <th scope="col" className="px-5 py-2.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Officers
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-cream-200">
                    {bundle.corps.items.map((row) => (
                      <tr key={row.corps_id}>
                        <td className="whitespace-nowrap px-5 py-2.5 text-xs font-medium text-forest-900">
                          {row.corps}
                          <span className="ml-2 font-mono text-[10px] text-ink-500">
                            {row.code}
                          </span>
                        </td>
                        <td className="w-1/2 px-3 py-2.5">
                          <CountBar value={row.officer_count} max={corpsMax} />
                        </td>
                        <td className="px-5 py-2.5 text-right text-xs font-semibold tabular-nums text-forest-800">
                          {row.officer_count}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr className="bg-cream-50/60">
                      <td className="px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">
                        Total
                      </td>
                      <td />
                      <td className="px-5 py-2.5 text-right text-xs font-semibold tabular-nums text-forest-900">
                        {bundle.corps.total_officers}
                      </td>
                    </tr>
                  </tfoot>
                </table>
              )}
            </ReportShell>
          </div>

          <ReportShell
            id="report-completion"
            title="Course completion rates"
            description="Completed, incomplete, and withdrawn placements per course serial"
            canExport={canExport}
            busyFormat={
              exporting === 'completion-csv'
                ? 'csv'
                : exporting === 'completion-pdf'
                  ? 'pdf'
                  : null
            }
            disabled={exporting !== null}
            onExport={(format) =>
              exportFor(
                `completion-${format}`,
                format,
                reportsApi.exportPath.courseCompletion(format),
                'course-completion',
              )
            }
          >
            {bundle.completion.items.length === 0 ? (
              <EmptyState
                compact
                icon={BarChart3}
                title="No completion data"
                description="Completion rates appear once officers are rostered onto courses and attendance is recorded."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-cream-200 text-left">
                  <thead className="bg-cream-50/70">
                    <tr>
                      <th scope="col" className="px-5 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Course
                      </th>
                      <th scope="col" className="whitespace-nowrap px-3 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Status
                      </th>
                      <th scope="col" className="whitespace-nowrap px-3 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Dates
                      </th>
                      <th scope="col" className="whitespace-nowrap px-3 py-2.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Roster
                      </th>
                      <th scope="col" className="whitespace-nowrap px-3 py-2.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Completed
                      </th>
                      <th scope="col" className="whitespace-nowrap px-3 py-2.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Incomplete
                      </th>
                      <th scope="col" className="whitespace-nowrap px-3 py-2.5 text-right text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Withdrawn
                      </th>
                      <th scope="col" className="whitespace-nowrap px-5 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Completion
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-cream-200">
                    {bundle.completion.items.map((row) => (
                      <tr key={row.course_id} className="hover:bg-cream-50/50">
                        <td className="px-5 py-3">
                          <p className="text-xs font-semibold text-forest-900">
                            {row.code}
                          </p>
                          <p className="mt-0.5 text-[11px] text-ink-500">
                            {row.title}
                          </p>
                        </td>
                        <td className="whitespace-nowrap px-3 py-3">
                          <span
                            className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] ring-1 ring-inset ${
                              COURSE_STATUS_TONES[row.status]
                            }`}
                          >
                            {COURSE_STATUS_LABELS[row.status]}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-3 py-3 text-[11px] text-ink-600">
                          {row.start_date ? formatServiceDate(row.start_date) : '—'}
                          {row.end_date ? ` – ${formatServiceDate(row.end_date)}` : ''}
                        </td>
                        <td className="px-3 py-3 text-right text-xs tabular-nums text-ink-700">
                          {row.roster_count}
                        </td>
                        <td className="px-3 py-3 text-right text-xs tabular-nums text-emerald-700">
                          {row.completed_count}
                        </td>
                        <td className="px-3 py-3 text-right text-xs tabular-nums text-amber-700">
                          {row.incomplete_count}
                        </td>
                        <td className="px-3 py-3 text-right text-xs tabular-nums text-red-700">
                          {row.withdrawn_count}
                        </td>
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <div className="h-1.5 w-20 overflow-hidden rounded-full bg-cream-100">
                              <div
                                className="h-full rounded-full bg-forest-600"
                                style={{
                                  width: `${Math.min(100, Math.max(0, row.completion_rate))}%`,
                                }}
                              />
                            </div>
                            <span className="w-12 text-right text-xs font-semibold tabular-nums text-forest-800">
                              {formatPercent(row.completion_rate)}
                            </span>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </ReportShell>

          <p className="flex items-start gap-2 px-1 text-[11px] leading-5 text-ink-500">
            <TrendingUp className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-600" aria-hidden="true" />
            Completion is measured against the rostered cohort excluding cancelled
            courses. Exports reflect the figures currently on screen and are
            restricted to holders of <span className="font-semibold">reports:export</span>.
          </p>
        </>
      ) : null}
    </div>
  )
}
