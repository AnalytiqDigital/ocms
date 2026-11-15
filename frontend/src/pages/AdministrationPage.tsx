import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search,
  SearchX,
  ShieldCheck,
  UserPlus,
  UsersRound,
  X,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { ResetPasswordDialog } from '@/components/users/ResetPasswordDialog'
import { UserFormDialog } from '@/components/users/UserFormDialog'
import { UserTable, UserTableSkeleton } from '@/components/users/UserTable'
import { useAuth } from '@/context/AuthContext'
import { ApiError } from '@/lib/api'
import { usersApi } from '@/lib/users'
import type { Permission, Role } from '@/types/auth'
import type { ManagedUser, UserListResponse } from '@/types/users'

const PAGE_SIZE = 20

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export function AdministrationPage() {
  const { user: currentUser } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const q = searchParams.get('q') ?? ''
  const roleCode = searchParams.get('role') ?? ''
  const statusParam = searchParams.get('status')
  const status: '' | 'active' | 'inactive' =
    statusParam === 'active' || statusParam === 'inactive' ? statusParam : ''
  const pageParam = Number(searchParams.get('page') ?? '1')
  const page =
    Number.isFinite(pageParam) && pageParam > 0 ? Math.floor(pageParam) : 1

  const [searchInput, setSearchInput] = useState(q)
  const [data, setData] = useState<UserListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)
  const [refreshToken, setRefreshToken] = useState(0)
  const [roles, setRoles] = useState<Role[]>([])
  const [permissions, setPermissions] = useState<Permission[]>([])
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<ManagedUser | null>(null)
  const [resetting, setResetting] = useState<ManagedUser | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const canManage = currentUser?.permissions.includes('users:manage') ?? false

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
      usersApi.roles(controller.signal),
      usersApi.permissions(controller.signal),
    ])
      .then(([roleList, permissionList]) => {
        setRoles(roleList)
        setPermissions(permissionList)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          requestError instanceof Error
            ? requestError.message
            : 'Roles and permissions could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setListError(null)
    usersApi
      .list(
        {
          q: q || undefined,
          role: roleCode || undefined,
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
            : 'User accounts could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [q, roleCode, status, page, refreshToken, updateParams])

  const activeCount = [q, roleCode, status].filter(Boolean).length

  const roleOptions = useMemo(
    () => [...roles].sort((first, second) => first.name.localeCompare(second.name)),
    [roles],
  )

  function clearFilters() {
    setSearchInput('')
    updateParams({ q: null, role: null, status: null })
  }

  function goToPage(nextPage: number) {
    updateParams(nextPage <= 1 ? { page: null } : { page: String(nextPage) }, true)
  }

  function openCreate() {
    setEditing(null)
    setFormOpen(true)
  }

  function openEdit(user: ManagedUser) {
    setEditing(user)
    setFormOpen(true)
  }

  async function toggleActive(user: ManagedUser) {
    setBusyId(user.id)
    setActionError(null)
    try {
      if (user.is_active) {
        await usersApi.deactivate(user.id)
        setNotice(`${user.full_name}'s account has been deactivated.`)
      } else {
        await usersApi.update(user.id, { is_active: true })
        setNotice(`${user.full_name}'s account has been reactivated.`)
      }
      setRefreshToken((token) => token + 1)
    } catch (requestError) {
      setActionError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The account could not be updated. Please try again.',
      )
    } finally {
      setBusyId(null)
    }
  }

  const firstRow = data && data.total > 0 ? (data.page - 1) * data.page_size + 1 : 0
  const lastRow = data ? Math.min(data.page * data.page_size, data.total) : 0

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="System administration"
        title="User management"
        description="Create accounts for personnel administrators, trainers, approving authorities, and officers. Assign roles to control module access and privileged actions."
        actions={
          canManage ? (
            <button type="button" onClick={openCreate} className="ocms-btn-primary">
              <UserPlus className="h-4 w-4" aria-hidden="true" />
              Create user
            </button>
          ) : null
        }
      />

      {notice ? (
        <div
          role="status"
          className="flex items-start justify-between gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs leading-5 text-emerald-900"
        >
          <p className="flex items-start gap-2">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {notice}
          </p>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="text-emerald-800 hover:text-emerald-950"
            aria-label="Dismiss message"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      {actionError ? (
        <div
          role="alert"
          className="flex items-start justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
        >
          <p className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            {actionError}
          </p>
          <button
            type="button"
            onClick={() => setActionError(null)}
            className="text-red-700 hover:text-red-950"
            aria-label="Dismiss error"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      ) : null}

      {referenceError ? (
        <div
          role="status"
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-5 text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p>
            Roles and permissions could not be loaded, so role filters and
            privilege previews may be missing. {referenceError}
          </p>
        </div>
      ) : null}

      <section className="ocms-card p-4" aria-label="User account filters">
        <div className="mb-3 flex items-center justify-between gap-3">
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-500">
            Filter accounts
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
          <div className="lg:col-span-6">
            <label
              htmlFor="user-search"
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
                id="user-search"
                type="search"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                placeholder="Name, email, or service number"
                className="ocms-input pl-9"
                autoComplete="off"
              />
            </div>
          </div>
          <div className="lg:col-span-3">
            <label
              htmlFor="user-role-filter"
              className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Role
            </label>
            <select
              id="user-role-filter"
              value={roleCode}
              onChange={(event) => updateParams({ role: event.target.value })}
              className="ocms-input bg-white"
            >
              <option value="">All roles</option>
              {roleOptions.map((role) => (
                <option key={role.id} value={role.code}>
                  {role.name}
                </option>
              ))}
            </select>
          </div>
          <div className="lg:col-span-3">
            <label
              htmlFor="user-status-filter"
              className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Status
            </label>
            <select
              id="user-status-filter"
              value={status}
              onChange={(event) => updateParams({ status: event.target.value })}
              className="ocms-input bg-white"
            >
              <option value="">All statuses</option>
              <option value="active">Active only</option>
              <option value="inactive">Inactive only</option>
            </select>
          </div>
        </div>
      </section>

      <section className="ocms-card overflow-hidden" aria-labelledby="user-accounts">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4">
          <div>
            <h2
              id="user-accounts"
              className="text-sm font-semibold text-forest-900"
            >
              System accounts
            </h2>
            <p className="mt-0.5 text-xs text-ink-500">
              {loading && data === null
                ? 'Loading user accounts…'
                : data
                  ? `${data.total} account${data.total === 1 ? '' : 's'} ${
                      activeCount > 0 ? 'matching filters' : 'on record'
                    }${loading ? ' · updating…' : ''}`
                  : 'User accounts unavailable'}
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
              Unable to load user accounts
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
          <UserTableSkeleton />
        ) : data && data.items.length > 0 ? (
          <UserTable
            users={data.items}
            currentUserId={currentUser?.id ?? null}
            canManage={canManage}
            busyId={busyId}
            onEdit={openEdit}
            onResetPassword={setResetting}
            onToggleActive={toggleActive}
          />
        ) : activeCount > 0 ? (
          <EmptyState
            icon={SearchX}
            title="No accounts match these filters"
            description="Adjust the search term, role, or status filter to broaden the account results."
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
            icon={UsersRound}
            title="No user accounts yet"
            description="Create accounts for the personnel who will operate and oversee the courses management system."
            action={
              canManage ? (
                <button type="button" onClick={openCreate} className="ocms-btn-primary">
                  <UserPlus className="h-4 w-4" aria-hidden="true" />
                  Create user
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

      <section className="ocms-card flex items-start gap-3 px-5 py-4">
        <ShieldCheck
          className="mt-0.5 h-4 w-4 shrink-0 text-gold-600"
          aria-hidden="true"
        />
        <div>
          <p className="text-xs font-semibold text-forest-900">
            Access safeguards
          </p>
          <p className="mt-1 text-[11px] leading-5 text-ink-600">
            At least one active Super Administrator must remain on the system.
            Accounts cannot deactivate themselves, and deactivated accounts can
            be reactivated without losing their role assignments.
          </p>
        </div>
      </section>

      {formOpen ? (
        <UserFormDialog
          mode={editing ? 'edit' : 'create'}
          user={editing ?? undefined}
          roles={roles}
          permissions={permissions}
          onClose={() => setFormOpen(false)}
          onSaved={(saved) => {
            setFormOpen(false)
            setNotice(
              editing
                ? `${saved.full_name}'s account was updated.`
                : `${saved.full_name}'s account was created.`,
            )
            setRefreshToken((token) => token + 1)
          }}
        />
      ) : null}

      {resetting ? (
        <ResetPasswordDialog
          user={resetting}
          onClose={() => setResetting(null)}
          onReset={(saved) => {
            setResetting(null)
            setNotice(`Password reset for ${saved.email}.`)
            setRefreshToken((token) => token + 1)
          }}
        />
      ) : null}
    </div>
  )
}
