import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  CalendarRange,
  ChevronLeft,
  ChevronRight,
  Download,
  FileSpreadsheet,
  FileText,
  RefreshCw,
  ScrollText,
  Search,
  SearchX,
  X,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { useAuth } from '@/context/AuthContext'
import { ApiError, downloadFile } from '@/lib/api'
import {
  auditActionLabel,
  auditActionTone,
  auditApi,
} from '@/lib/audit'
import { formatDateTime } from '@/lib/format'
import type {
  AuditActionType,
  AuditLogEntry,
  AuditLogListResponse,
} from '@/types/audit'

const PAGE_SIZE = 25

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function readPage(value: string | null): number {
  const parsed = Number(value ?? '1')
  return Number.isFinite(parsed) && parsed > 0 ? Math.floor(parsed) : 1
}

interface ExportButtonProps {
  format: 'csv' | 'pdf'
  busy: boolean
  disabled: boolean
  total: number
  onClick: () => void
}

function ExportButton({
  format,
  busy,
  disabled,
  total,
  onClick,
}: ExportButtonProps) {
  const Icon = format === 'csv' ? FileSpreadsheet : FileText
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled || busy || total === 0}
      className="ocms-btn-secondary px-3 py-1.5 text-xs"
    >
      {busy ? (
        <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
      ) : (
        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      )}
      {format.toUpperCase()}
    </button>
  )
}

export function SystemActivityPage() {
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const q = searchParams.get('q') ?? ''
  const actionType = searchParams.get('action_type') ?? ''
  const dateFrom = searchParams.get('date_from') ?? ''
  const dateTo = searchParams.get('date_to') ?? ''
  const page = readPage(searchParams.get('page'))

  const [searchInput, setSearchInput] = useState(q)
  const [data, setData] = useState<AuditLogListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)
  const [catalog, setCatalog] = useState<AuditActionType[]>([])
  const [catalogError, setCatalogError] = useState<string | null>(null)
  const [exporting, setExporting] = useState<'csv' | 'pdf' | null>(null)
  const [exportError, setExportError] = useState<string | null>(null)

  const canExport = user?.permissions.includes('reports:export') ?? false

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
    setCatalogError(null)
    auditApi
      .actionTypes(controller.signal)
      .then(setCatalog)
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setCatalogError(
          requestError instanceof Error
            ? requestError.message
            : 'Action types could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [refreshToken])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setListError(null)
    auditApi
      .list(
        {
          q: q || undefined,
          action_type: actionType || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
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
            : 'System activity could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [q, actionType, dateFrom, dateTo, page, refreshToken, updateParams])

  const actionOptions = useMemo(() => {
    const options = [...catalog].sort((first, second) =>
      auditActionLabel(first.action_type).localeCompare(
        auditActionLabel(second.action_type),
      ),
    )
    if (
      actionType &&
      !options.some((option) => option.action_type === actionType)
    ) {
      options.unshift({ action_type: actionType, count: 0 })
    }
    return options
  }, [catalog, actionType])

  const activeCount = [q, actionType, dateFrom, dateTo].filter(Boolean).length
  const firstRow = data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0

  function clearFilters() {
    setSearchInput('')
    updateParams({ q: null, action_type: null, date_from: null, date_to: null })
  }

  function goToPage(nextPage: number) {
    updateParams(nextPage <= 1 ? { page: null } : { page: String(nextPage) }, true)
  }

  async function runExport(format: 'csv' | 'pdf') {
    setExporting(format)
    setExportError(null)
    try {
      await downloadFile(
        auditApi.exportPath(
          {
            q: q || undefined,
            action_type: actionType || undefined,
            date_from: dateFrom || undefined,
            date_to: dateTo || undefined,
          },
          format,
        ),
        `audit-trail.${format}`,
      )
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

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="System oversight"
        title="System activity"
        description="Every privileged action across the command, in reverse chronological order — nominations, overrides, promotions, eligibility exceptions, and account administration."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {canExport ? (
              <>
                <ExportButton
                  format="csv"
                  busy={exporting === 'csv'}
                  disabled={exporting !== null}
                  total={data?.total ?? 0}
                  onClick={() => void runExport('csv')}
                />
                <ExportButton
                  format="pdf"
                  busy={exporting === 'pdf'}
                  disabled={exporting !== null}
                  total={data?.total ?? 0}
                  onClick={() => void runExport('pdf')}
                />
              </>
            ) : (
              <p className="inline-flex items-center gap-1.5 rounded-lg border border-cream-200 bg-white px-3 py-2 text-[11px] font-medium text-ink-500">
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                Export requires reports:export
              </p>
            )}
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
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      {catalogError ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-5 text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            The action-type catalogue could not be loaded, so the action filter
            only lists observed values. {catalogError}
          </p>
        </div>
      ) : null}

      <section className="ocms-card p-4" aria-label="System activity filters">
        <div className="mb-3 flex items-center justify-between gap-3">
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-500">
            Filter activity
          </p>
          {activeCount > 0 ? (
            <button
              type="button"
              onClick={clearFilters}
              className="inline-flex items-center gap-1 text-xs font-semibold text-forest-700 transition-colors hover:text-gold-600"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              Clear filters
            </button>
          ) : null}
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <label
              htmlFor="activity-search"
              className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Search
            </label>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500/60"
                aria-hidden="true"
              />
              <input
                id="activity-search"
                type="search"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                placeholder="Actor, target, or description"
                className="ocms-input pl-9"
                autoComplete="off"
              />
            </div>
          </div>
          <div className="lg:col-span-4">
            <label
              htmlFor="activity-action"
              className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Action
            </label>
            <select
              id="activity-action"
              value={actionType}
              onChange={(event) =>
                updateParams({ action_type: event.target.value })
              }
              className="ocms-input bg-white"
            >
              <option value="">All actions</option>
              {actionOptions.map((option) => (
                <option key={option.action_type} value={option.action_type}>
                  {auditActionLabel(option.action_type)}
                  {option.count > 0 ? ` (${option.count})` : ''}
                </option>
              ))}
            </select>
          </div>
          <div className="lg:col-span-2">
            <label
              htmlFor="activity-from"
              className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              From
            </label>
            <input
              id="activity-from"
              type="date"
              value={dateFrom}
              max={dateTo || undefined}
              onChange={(event) => updateParams({ date_from: event.target.value })}
              className="ocms-input bg-white"
            />
          </div>
          <div className="lg:col-span-2">
            <label
              htmlFor="activity-to"
              className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              To
            </label>
            <input
              id="activity-to"
              type="date"
              value={dateTo}
              min={dateFrom || undefined}
              onChange={(event) => updateParams({ date_to: event.target.value })}
              className="ocms-input bg-white"
            />
          </div>
        </div>
        {activeCount > 0 && dateFrom && dateTo && dateFrom > dateTo ? (
          <p className="mt-3 flex items-center gap-1.5 text-[11px] text-amber-800">
            <CalendarRange className="h-3.5 w-3.5" aria-hidden="true" />
            The start date is after the end date, so no events will match.
          </p>
        ) : null}
      </section>

      <section className="ocms-card overflow-hidden" aria-labelledby="activity-trail">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2 id="activity-trail" className="text-sm font-semibold text-forest-900">
              Activity trail
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Loading system activity…'
                : data
                  ? `${data.total} event${data.total === 1 ? '' : 's'} ${
                      activeCount > 0 ? 'matching filters' : 'on record'
                    }${loading ? ' · updating…' : ''}`
                  : 'System activity unavailable'}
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
              Unable to load system activity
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
          <div className="space-y-2 px-5 py-5" aria-hidden="true">
            {[0, 1, 2, 3, 4].map((slot) => (
              <div
                key={slot}
                className="h-13 animate-pulse rounded-lg bg-cream-100"
              />
            ))}
          </div>
        ) : data && data.items.length > 0 ? (
          <ActivityTable rows={data.items} />
        ) : activeCount > 0 ? (
          <EmptyState
            icon={SearchX}
            title="No activity matches these filters"
            description="Adjust the search term, action, or date range to broaden the audit results."
            action={
              <button
                type="button"
                onClick={clearFilters}
                className="ocms-btn-secondary"
              >
                Clear all filters
              </button>
            }
          />
        ) : (
          <EmptyState
            icon={ScrollText}
            title="No system activity recorded yet"
            description="Privileged actions are written to this trail as they occur — nominations, overrides, promotions, and account changes."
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

      <p className="flex items-start gap-2 px-1 text-[11px] leading-5 text-ink-500">
        <ScrollText className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-600" aria-hidden="true" />
        Audit entries are immutable and written in the same transaction as the
        action they record. Exports include every matching event, capped at 5,000
        rows.
      </p>
    </div>
  )
}

function ActivityTable({ rows }: { rows: AuditLogEntry[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-cream-200 text-left">
        <thead className="bg-cream-50/70">
          <tr>
            <th
              scope="col"
              className="whitespace-nowrap px-5 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Timestamp
            </th>
            <th
              scope="col"
              className="whitespace-nowrap px-3 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Action
            </th>
            <th
              scope="col"
              className="whitespace-nowrap px-3 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Actor
            </th>
            <th
              scope="col"
              className="px-3 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Target
            </th>
            <th
              scope="col"
              className="px-5 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Description
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-cream-200 bg-white">
          {rows.map((row) => (
            <tr key={row.id} className="align-top hover:bg-cream-50/50">
              <td className="whitespace-nowrap px-5 py-3 text-[11px] text-ink-600">
                <time dateTime={row.timestamp}>{formatDateTime(row.timestamp)}</time>
              </td>
              <td className="whitespace-nowrap px-3 py-3">
                <span
                  className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] ring-1 ring-inset ${auditActionTone(
                    row.action_type,
                  )}`}
                >
                  {auditActionLabel(row.action_type)}
                </span>
              </td>
              <td className="px-3 py-3 text-[11px] text-ink-700">
                <p className="font-semibold text-forest-900">{row.actor_name || 'System'}</p>
                {row.actor_role ? (
                  <p className="mt-0.5 text-[10px] uppercase tracking-[0.06em] text-ink-500">
                    {row.actor_role}
                  </p>
                ) : null}
              </td>
              <td className="max-w-[16rem] px-3 py-3 text-[11px] font-medium text-forest-800">
                {row.target_entity}
              </td>
              <td className="min-w-[18rem] max-w-[30rem] px-5 py-3 text-[11px] leading-5 text-ink-600">
                {row.description || '—'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
