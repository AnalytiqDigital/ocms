import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  SearchX,
  UploadCloud,
  UserPlus,
  UsersRound,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { ImportOfficersDialog } from '@/components/officers/ImportOfficersDialog'
import { OfficerFilters, type OfficerFilterValues } from '@/components/officers/OfficerFilters'
import { OfficerFormDialog } from '@/components/officers/OfficerFormDialog'
import { OfficerTable } from '@/components/officers/OfficerTable'
import { useAuth } from '@/context/AuthContext'
import { personnelApi } from '@/lib/personnel'
import type {
  OfficerListResponse,
  PersonnelReference,
} from '@/types/personnel'

const PAGE_SIZE = 20

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export function OfficersPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()

  const q = searchParams.get('q') ?? ''
  const rankId = searchParams.get('rank') ?? ''
  const corpsId = searchParams.get('corps') ?? ''
  const unitId = searchParams.get('unit') ?? ''
  const statusParam = searchParams.get('status')
  const status: OfficerFilterValues['status'] =
    statusParam === 'active' || statusParam === 'inactive' ? statusParam : ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [searchInput, setSearchInput] = useState(q)
  const [data, setData] = useState<OfficerListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)
  const [reference, setReference] = useState<PersonnelReference | null>(null)
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [importOpen, setImportOpen] = useState(false)

  const canWrite = user?.permissions.includes('officers:write') ?? false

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
    personnelApi
      .reference(controller.signal)
      .then((result) => {
        setReference(result)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          requestError instanceof Error
            ? requestError.message
            : 'Personnel reference data could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setListError(null)
    personnelApi
      .list(
        {
          q: q || undefined,
          rank_id: rankId || undefined,
          corps_id: corpsId || undefined,
          unit_id: unitId || undefined,
          is_active: status === '' ? undefined : status === 'active',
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
            : 'The officer registry could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [q, rankId, corpsId, unitId, status, page, refreshToken, updateParams])

  const filterValues: OfficerFilterValues = useMemo(
    () => ({
      search: searchInput,
      rankId,
      corpsId,
      unitId,
      status,
    }),
    [searchInput, rankId, corpsId, unitId, status],
  )

  const activeCount = [q, rankId, corpsId, unitId, status].filter(Boolean).length

  function handleFilterChange(patch: Partial<OfficerFilterValues>) {
    if (patch.search !== undefined) {
      setSearchInput(patch.search)
      return
    }
    updateParams({
      rank: patch.rankId !== undefined ? patch.rankId : rankId,
      corps: patch.corpsId !== undefined ? patch.corpsId : corpsId,
      unit: patch.unitId !== undefined ? patch.unitId : unitId,
      status: patch.status !== undefined ? patch.status : status,
    })
  }

  function handleClearFilters() {
    setSearchInput('')
    updateParams({
      q: null,
      rank: null,
      corps: null,
      unit: null,
      status: null,
    })
  }

  function goToPage(nextPage: number) {
    updateParams(
      nextPage <= 1 ? { page: null } : { page: String(nextPage) },
      true,
    )
  }

  const firstRow = data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Personnel management"
        title="Officers"
        description="Search, review, and maintain the officer registry. Service records, career timelines, and qualifications are held against each officer profile."
        actions={
          canWrite ? (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setImportOpen(true)}
                className="ocms-btn-secondary"
              >
                <UploadCloud className="h-4 w-4" aria-hidden="true" />
                Import CSV
              </button>
              <button
                type="button"
                onClick={() => setFormOpen(true)}
                className="ocms-btn-primary"
              >
                <UserPlus className="h-4 w-4" aria-hidden="true" />
                Register officer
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
            Reference data could not be loaded, so filter options may be
            incomplete. {referenceError}
          </p>
        </div>
      ) : null}

      <OfficerFilters
        reference={reference}
        values={filterValues}
        onChange={handleFilterChange}
        onClear={handleClearFilters}
        activeCount={activeCount}
      />

      <section
        className="ocms-card overflow-hidden"
        aria-labelledby="personnel-registry"
      >
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2
              id="personnel-registry"
              className="text-sm font-semibold text-forest-900"
            >
              Personnel registry
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Loading officer records…'
                : data
                  ? `${data.total} officer${data.total === 1 ? '' : 's'} ${
                      activeCount > 0 ? 'matching filters' : 'on record'
                    }${loading ? ' · updating…' : ''}`
                  : 'Officer records unavailable'}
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
              Unable to load the registry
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
          <OfficerTable officers={[]} loading />
        ) : data && data.items.length > 0 ? (
          <OfficerTable officers={data.items} />
        ) : activeCount > 0 ? (
          <EmptyState
            icon={SearchX}
            title="No officers match these filters"
            description="Adjust the search term, rank, corps, formation, or status filters to broaden the registry results."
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
            icon={UsersRound}
            title="The officer registry is empty"
            description="Register an officer individually or import a CSV file to begin building the personnel registry."
            action={
              canWrite ? (
                <div className="flex flex-wrap justify-center gap-2">
                  <button
                    type="button"
                    onClick={() => setFormOpen(true)}
                    className="ocms-btn-primary"
                  >
                    <UserPlus className="h-4 w-4" aria-hidden="true" />
                    Register officer
                  </button>
                  <button
                    type="button"
                    onClick={() => setImportOpen(true)}
                    className="ocms-btn-secondary"
                  >
                    <UploadCloud className="h-4 w-4" aria-hidden="true" />
                    Import CSV
                  </button>
                </div>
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

      {formOpen ? (
        <OfficerFormDialog
          mode="create"
          reference={reference}
          onClose={() => setFormOpen(false)}
          onSaved={(saved) => {
            setFormOpen(false)
            navigate(`/officers/${saved.id}`)
          }}
        />
      ) : null}

      {importOpen ? (
        <ImportOfficersDialog
          onClose={() => setImportOpen(false)}
          onImported={(result) => {
            if (result.created > 0) {
              setRefreshToken((token) => token + 1)
            }
          }}
        />
      ) : null}
    </div>
  )
}
