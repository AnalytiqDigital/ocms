import { useId, useMemo, useState, type FormEvent } from 'react'
import { KeyRound, LoaderCircle, ShieldCheck, UserPlus } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import {
  MIN_PASSWORD_LENGTH,
  passwordProblems,
  usersApi,
} from '@/lib/users'
import type { Permission, Role } from '@/types/auth'
import type { ManagedUser, UserUpdateInput } from '@/types/users'

interface UserFormDialogProps {
  mode: 'create' | 'edit'
  roles: Role[]
  permissions: Permission[]
  user?: ManagedUser
  onClose: () => void
  onSaved: (user: ManagedUser) => void
}

interface FormState {
  email: string
  password: string
  confirmPassword: string
  firstName: string
  lastName: string
  rank: string
  serviceNumber: string
  phone: string
  roleIds: string[]
}

function initialState(user?: ManagedUser): FormState {
  return {
    email: user?.email ?? '',
    password: '',
    confirmPassword: '',
    firstName: user?.first_name ?? '',
    lastName: user?.last_name ?? '',
    rank: user?.rank ?? '',
    serviceNumber: user?.service_number ?? '',
    phone: user?.phone ?? '',
    roleIds: user?.roles.map((role) => role.id) ?? [],
  }
}

export function UserFormDialog({
  mode,
  roles,
  permissions,
  user,
  onClose,
  onSaved,
}: UserFormDialogProps) {
  const formId = useId()
  const [form, setForm] = useState<FormState>(() => initialState(user))
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const permissionNames = useMemo(() => {
    const catalogue = new Map(
      permissions.map((permission) => [permission.code, permission]),
    )
    return catalogue
  }, [permissions])

  const selectedPermissions = useMemo(() => {
    const codes = new Set<string>()
    for (const role of roles) {
      if (!form.roleIds.includes(role.id)) continue
      for (const permission of role.permissions) {
        codes.add(permission.code)
      }
    }
    const groups = new Map<string, Permission[]>()
    for (const code of codes) {
      const permission = permissionNames.get(code) ?? {
        id: code,
        code,
        name: code,
        group_name: 'Other',
        description: '',
      }
      const group = groups.get(permission.group_name) ?? []
      group.push(permission)
      groups.set(permission.group_name, group)
    }
    return [...groups.entries()]
      .sort(([first], [second]) => first.localeCompare(second))
      .map(([groupName, entries]) => ({
        groupName,
        entries: entries.sort((first, second) =>
          first.name.localeCompare(second.name),
        ),
      }))
  }, [form.roleIds, permissionNames, roles])

  const permissionCount = selectedPermissions.reduce(
    (total, group) => total + group.entries.length,
    0,
  )

  function update<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }))
  }

  function toggleRole(roleId: string) {
    setForm((current) => {
      const selected = current.roleIds.includes(roleId)
      return {
        ...current,
        roleIds: selected
          ? current.roleIds.filter((id) => id !== roleId)
          : [...current.roleIds, roleId],
      }
    })
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)

    if (!form.email.trim()) {
      setError('Enter the email address the user will sign in with.')
      return
    }
    if (!form.firstName.trim() || !form.lastName.trim()) {
      setError('First and last name are required.')
      return
    }
    if (form.roleIds.length === 0) {
      setError('Assign at least one role so the user has access to the system.')
      return
    }

    if (mode === 'create') {
      const problems = passwordProblems(form.password)
      if (problems.length > 0) {
        setError(`Password is too weak. ${problems.join(' ')}`)
        return
      }
      if (form.password !== form.confirmPassword) {
        setError('The password confirmation does not match.')
        return
      }
    }

    setSubmitting(true)
    try {
      const common = {
        email: form.email.trim(),
        first_name: form.firstName.trim(),
        last_name: form.lastName.trim(),
        rank: form.rank.trim() || null,
        service_number: form.serviceNumber.trim() || null,
        phone: form.phone.trim() || null,
        role_ids: form.roleIds,
      }

      let saved: ManagedUser
      if (mode === 'create') {
        saved = await usersApi.create({ ...common, password: form.password })
      } else if (user) {
        const payload: UserUpdateInput = {}
        if (common.email.toLowerCase() !== user.email.toLowerCase()) {
          payload.email = common.email
        }
        if (common.first_name !== user.first_name) {
          payload.first_name = common.first_name
        }
        if (common.last_name !== user.last_name) {
          payload.last_name = common.last_name
        }
        if ((common.rank ?? '') !== (user.rank ?? '')) {
          payload.rank = common.rank
        }
        if ((common.service_number ?? '') !== (user.service_number ?? '')) {
          payload.service_number = common.service_number
        }
        if ((common.phone ?? '') !== (user.phone ?? '')) {
          payload.phone = common.phone
        }
        const currentRoleIds = new Set(user.roles.map((role) => role.id))
        const unchanged =
          currentRoleIds.size === form.roleIds.length &&
          form.roleIds.every((id) => currentRoleIds.has(id))
        if (!unchanged) {
          payload.role_ids = form.roleIds
        }
        saved =
          Object.keys(payload).length === 0
            ? user
            : await usersApi.update(user.id, payload)
      } else {
        throw new Error('No account selected for editing.')
      }

      onSaved(saved)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The account could not be saved. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  const isCreate = mode === 'create'

  return (
    <Modal
      title={isCreate ? 'Create user account' : `Edit ${user?.full_name ?? 'account'}`}
      eyebrow="System administration"
      description="Accounts sign in with an email address and password. Roles determine which modules and actions the account can use."
      width="xl"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-ink-500">
            {form.roleIds.length} role{form.roleIds.length === 1 ? '' : 's'} ·{' '}
            {permissionCount} granted permission
            {permissionCount === 1 ? '' : 's'}
          </p>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="ocms-btn-secondary">
              Cancel
            </button>
            <button
              type="submit"
              form={formId}
              disabled={submitting}
              className="ocms-btn-primary"
            >
              {submitting ? (
                <LoaderCircle
                  className="h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
              ) : isCreate ? (
                <UserPlus className="h-4 w-4" aria-hidden="true" />
              ) : (
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              )}
              {isCreate ? 'Create account' : 'Save changes'}
            </button>
          </div>
        </div>
      }
    >
      <form id={formId} onSubmit={handleSubmit} className="space-y-6">
        {error ? (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
          >
            {error}
          </div>
        ) : null}

        <section aria-labelledby="user-identity">
          <h3
            id="user-identity"
            className="text-xs font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Identity
          </h3>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="user-email" className="ocms-label">
                Email address
                <span className="ml-0.5 text-red-600" aria-hidden="true">
                  *
                </span>
              </label>
              <input
                id="user-email"
                type="email"
                value={form.email}
                onChange={(event) => update('email', event.target.value)}
                className="ocms-input"
                placeholder="officer.name@army.mil.ng"
                autoComplete="off"
                required
              />
            </div>
            <div>
              <label htmlFor="user-first-name" className="ocms-label">
                First name
                <span className="ml-0.5 text-red-600" aria-hidden="true">
                  *
                </span>
              </label>
              <input
                id="user-first-name"
                value={form.firstName}
                onChange={(event) => update('firstName', event.target.value)}
                className="ocms-input"
                maxLength={100}
                required
              />
            </div>
            <div>
              <label htmlFor="user-last-name" className="ocms-label">
                Last name
                <span className="ml-0.5 text-red-600" aria-hidden="true">
                  *
                </span>
              </label>
              <input
                id="user-last-name"
                value={form.lastName}
                onChange={(event) => update('lastName', event.target.value)}
                className="ocms-input"
                maxLength={100}
                required
              />
            </div>
            <div>
              <label htmlFor="user-rank" className="ocms-label">
                Rank
              </label>
              <input
                id="user-rank"
                value={form.rank}
                onChange={(event) => update('rank', event.target.value)}
                className="ocms-input"
                placeholder="e.g. Lieutenant Colonel"
                maxLength={60}
              />
            </div>
            <div>
              <label htmlFor="user-service-number" className="ocms-label">
                Service number
              </label>
              <input
                id="user-service-number"
                value={form.serviceNumber}
                onChange={(event) => update('serviceNumber', event.target.value)}
                className="ocms-input"
                placeholder="e.g. N/12345"
                maxLength={50}
              />
              <p className="mt-1 text-[11px] text-ink-500">
                Letters, digits, slashes, and hyphens only.
              </p>
            </div>
            <div>
              <label htmlFor="user-phone" className="ocms-label">
                Telephone
              </label>
              <input
                id="user-phone"
                value={form.phone}
                onChange={(event) => update('phone', event.target.value)}
                className="ocms-input"
                placeholder="e.g. 0803 000 0000"
                maxLength={30}
              />
            </div>
          </div>
        </section>

        {isCreate ? (
          <section aria-labelledby="user-credentials">
            <h3
              id="user-credentials"
              className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
              Credentials
            </h3>
            <div className="mt-3 grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="user-password" className="ocms-label">
                  Initial password
                  <span className="ml-0.5 text-red-600" aria-hidden="true">
                    *
                  </span>
                </label>
                <input
                  id="user-password"
                  type="password"
                  value={form.password}
                  onChange={(event) => update('password', event.target.value)}
                  className="ocms-input"
                  autoComplete="new-password"
                  required
                />
                <p className="mt-1 text-[11px] text-ink-500">
                  At least {MIN_PASSWORD_LENGTH} characters, including a letter
                  and a number.
                </p>
              </div>
              <div>
                <label htmlFor="user-password-confirm" className="ocms-label">
                  Confirm password
                  <span className="ml-0.5 text-red-600" aria-hidden="true">
                    *
                  </span>
                </label>
                <input
                  id="user-password-confirm"
                  type="password"
                  value={form.confirmPassword}
                  onChange={(event) =>
                    update('confirmPassword', event.target.value)
                  }
                  className="ocms-input"
                  autoComplete="new-password"
                  required
                />
              </div>
            </div>
          </section>
        ) : (
          <p className="rounded-lg border border-cream-200 bg-cream-50/70 px-4 py-3 text-[11px] leading-5 text-ink-600">
            Passwords are never displayed. Use “Reset password” from the account
            row to issue a new one.
          </p>
        )}

        <section aria-labelledby="user-roles">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3
              id="user-roles"
              className="text-xs font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Roles
            </h3>
            <p className="text-[11px] text-ink-500">
              At least one role is required.
            </p>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {roles.map((role) => {
              const checked = form.roleIds.includes(role.id)
              return (
                <label
                  key={role.id}
                  className={`flex cursor-pointer items-start gap-3 rounded-lg border px-3.5 py-3 transition-colors ${
                    checked
                      ? 'border-gold-400 bg-gold-200/25'
                      : 'border-cream-300 bg-white hover:border-gold-300'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleRole(role.id)}
                    className="mt-0.5 h-4 w-4 accent-forest-800"
                  />
                  <span className="min-w-0">
                    <span className="block text-[13px] font-semibold text-forest-900">
                      {role.name}
                    </span>
                    <span className="mt-0.5 block text-[11px] leading-5 text-ink-500">
                      {role.permissions.length} permission
                      {role.permissions.length === 1 ? '' : 's'}
                      {role.description ? ` · ${role.description}` : ''}
                    </span>
                  </span>
                </label>
              )
            })}
          </div>
        </section>

        <section
          aria-labelledby="user-permissions"
          className="rounded-xl border border-cream-200 bg-cream-50/60 p-4"
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h3
              id="user-permissions"
              className="text-xs font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Effective privileges
            </h3>
            <p className="text-[11px] text-ink-500">
              {permissionCount} permission{permissionCount === 1 ? '' : 's'}{' '}
              granted across the selected roles
            </p>
          </div>
          {selectedPermissions.length === 0 ? (
            <p className="mt-3 text-xs text-ink-500">
              Select a role to preview the privileges this account will receive.
            </p>
          ) : (
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              {selectedPermissions.map((group) => (
                <div key={group.groupName}>
                  <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-gold-600">
                    {group.groupName}
                  </p>
                  <ul className="mt-1.5 space-y-1">
                    {group.entries.map((permission) => (
                      <li
                        key={permission.code}
                        className="text-[11px] leading-5 text-ink-700"
                      >
                        {permission.name}
                        <span className="ml-1.5 font-mono text-[10px] text-ink-500">
                          {permission.code}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
        </section>
      </form>
    </Modal>
  )
}
