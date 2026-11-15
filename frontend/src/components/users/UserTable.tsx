import {
  KeyRound,
  LoaderCircle,
  Pencil,
  UserCheck,
  UserX,
} from 'lucide-react'

import { formatDateTime } from '@/lib/format'
import { getInitials } from '@/lib/user'
import type { ManagedUser } from '@/types/users'

interface UserTableProps {
  users: ManagedUser[]
  currentUserId: string | null
  canManage: boolean
  busyId: string | null
  onEdit: (user: ManagedUser) => void
  onResetPassword: (user: ManagedUser) => void
  onToggleActive: (user: ManagedUser) => void
}

function AccountAvatar({ name }: { name: string }) {
  return (
    <span
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-gold-500/40 bg-gold-500/15 text-[11px] font-bold tracking-wide text-forest-900"
      aria-hidden="true"
    >
      {getInitials(name)}
    </span>
  )
}

function StatusBadge({ active }: { active: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.08em] ${
        active
          ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
          : 'border-cream-300 bg-cream-100 text-ink-600'
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          active ? 'bg-emerald-500' : 'bg-ink-500'
        }`}
        aria-hidden="true"
      />
      {active ? 'Active' : 'Inactive'}
    </span>
  )
}

function RoleBadges({ user }: { user: ManagedUser }) {
  return (
    <div className="flex max-w-[16rem] flex-wrap gap-1">
      {user.roles.map((role) => (
        <span
          key={role.id}
          className="inline-flex items-center rounded border border-forest-700/20 bg-forest-700/5 px-1.5 py-0.5 text-[10px] font-semibold text-forest-800"
        >
          {role.name}
        </span>
      ))}
    </div>
  )
}

function TableSkeleton() {
  return (
    <div className="space-y-3 p-5" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-center gap-4">
          <div className="h-9 w-9 animate-pulse rounded-full bg-cream-100" />
          <div className="flex-1 space-y-2">
            <div className="h-3 w-1/3 animate-pulse rounded bg-cream-100" />
            <div className="h-2.5 w-1/4 animate-pulse rounded bg-cream-100" />
          </div>
          <div className="hidden h-3 w-24 animate-pulse rounded bg-cream-100 sm:block" />
          <div className="h-5 w-16 animate-pulse rounded-full bg-cream-100" />
        </div>
      ))}
    </div>
  )
}

export function UserTable({
  users,
  currentUserId,
  canManage,
  busyId,
  onEdit,
  onResetPassword,
  onToggleActive,
}: UserTableProps) {
  return (
    <>
      <div className="hidden overflow-x-auto lg:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-cream-200 bg-cream-50/70 text-[10px] uppercase tracking-[0.12em] text-ink-500">
              <th scope="col" className="px-5 py-3 font-semibold">
                Account
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Rank / Service no.
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Roles
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Status
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Last sign-in
              </th>
              <th scope="col" className="px-5 py-3 text-right font-semibold">
                Actions
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cream-200/80">
            {users.map((user) => {
              const isSelf = user.id === currentUserId
              const busy = busyId === user.id
              return (
                <tr
                  key={user.id}
                  className="transition-colors hover:bg-cream-50/70"
                >
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-3">
                      <AccountAvatar name={user.full_name} />
                      <div className="min-w-0">
                        <p className="flex items-center gap-2 text-[13px] font-semibold text-forest-900">
                          <span className="truncate">{user.full_name}</span>
                          {isSelf ? (
                            <span className="rounded bg-gold-200/60 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.08em] text-forest-900">
                              You
                            </span>
                          ) : null}
                        </p>
                        <p className="max-w-[18rem] truncate text-[11px] text-ink-500">
                          {user.email}
                        </p>
                        <p className="mt-0.5 text-[10px] text-ink-500">
                          {user.permissions.length} permission
                          {user.permissions.length === 1 ? '' : 's'}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5">
                    <p className="text-xs font-medium text-forest-900">
                      {user.rank || 'No rank recorded'}
                    </p>
                    <p className="font-mono text-[11px] text-ink-500">
                      {user.service_number || '—'}
                    </p>
                  </td>
                  <td className="px-5 py-3.5">
                    <RoleBadges user={user} />
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5">
                    <StatusBadge active={user.is_active} />
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-[11px] text-ink-600">
                    {formatDateTime(user.last_login_at)}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5">
                    {canManage ? (
                      <div className="flex items-center justify-end gap-1">
                        <button
                          type="button"
                          onClick={() => onEdit(user)}
                          disabled={busy}
                          className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800 disabled:opacity-40"
                          aria-label={`Edit ${user.full_name}`}
                          title="Edit account"
                        >
                          <Pencil className="h-4 w-4" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onResetPassword(user)}
                          disabled={busy}
                          className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800 disabled:opacity-40"
                          aria-label={`Reset password for ${user.full_name}`}
                          title="Reset password"
                        >
                          <KeyRound className="h-4 w-4" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onToggleActive(user)}
                          disabled={busy || isSelf}
                          className={`flex h-8 w-8 items-center justify-center rounded-lg transition-colors disabled:opacity-40 ${
                            user.is_active
                              ? 'text-red-700 hover:bg-red-50'
                              : 'text-emerald-700 hover:bg-emerald-50'
                          }`}
                          aria-label={
                            user.is_active
                              ? `Deactivate ${user.full_name}`
                              : `Reactivate ${user.full_name}`
                          }
                          title={
                            isSelf
                              ? 'You cannot deactivate your own account'
                              : user.is_active
                                ? 'Deactivate account'
                                : 'Reactivate account'
                          }
                        >
                          {busy ? (
                            <LoaderCircle
                              className="h-4 w-4 animate-spin"
                              aria-hidden="true"
                            />
                          ) : user.is_active ? (
                            <UserX className="h-4 w-4" aria-hidden="true" />
                          ) : (
                            <UserCheck className="h-4 w-4" aria-hidden="true" />
                          )}
                        </button>
                      </div>
                    ) : (
                      <p className="text-right text-[10px] uppercase tracking-[0.08em] text-ink-500">
                        Read only
                      </p>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <ul className="divide-y divide-cream-200 lg:hidden">
        {users.map((user) => {
          const isSelf = user.id === currentUserId
          const busy = busyId === user.id
          return (
            <li key={user.id} className="px-4 py-4">
              <div className="flex items-start gap-3">
                <AccountAvatar name={user.full_name} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <p className="truncate text-sm font-semibold text-forest-900">
                      {user.full_name}
                      {isSelf ? (
                        <span className="ml-2 rounded bg-gold-200/60 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.08em] text-forest-900">
                          You
                        </span>
                      ) : null}
                    </p>
                    <StatusBadge active={user.is_active} />
                  </div>
                  <p className="truncate text-[11px] text-ink-500">{user.email}</p>
                  <p className="mt-1 text-[11px] text-ink-700">
                    {user.rank || 'No rank recorded'}
                    {user.service_number ? ` · ${user.service_number}` : ''}
                  </p>
                  <div className="mt-2">
                    <RoleBadges user={user} />
                  </div>
                  <p className="mt-1.5 text-[10px] text-ink-500">
                    Last sign-in {formatDateTime(user.last_login_at)}
                  </p>
                  {canManage ? (
                    <div className="mt-2 flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => onEdit(user)}
                        disabled={busy}
                        className="ocms-btn-secondary px-2.5 py-1.5 text-[11px]"
                      >
                        <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => onResetPassword(user)}
                        disabled={busy}
                        className="ocms-btn-secondary px-2.5 py-1.5 text-[11px]"
                      >
                        <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                        Reset password
                      </button>
                      <button
                        type="button"
                        onClick={() => onToggleActive(user)}
                        disabled={busy || isSelf}
                        className="ocms-btn-secondary px-2.5 py-1.5 text-[11px]"
                      >
                        {user.is_active ? (
                          <UserX className="h-3.5 w-3.5" aria-hidden="true" />
                        ) : (
                          <UserCheck
                            className="h-3.5 w-3.5"
                            aria-hidden="true"
                          />
                        )}
                        {user.is_active ? 'Deactivate' : 'Reactivate'}
                      </button>
                    </div>
                  ) : null}
                </div>
              </div>
            </li>
          )
        })}
      </ul>
    </>
  )
}

export { TableSkeleton as UserTableSkeleton }
