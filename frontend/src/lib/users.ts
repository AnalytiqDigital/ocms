import { apiRequest } from '@/lib/api'
import type { Permission, Role } from '@/types/auth'
import type {
  ManagedUser,
  UserCreateInput,
  UserListResponse,
  UserQuery,
  UserUpdateInput,
} from '@/types/users'

export const MIN_PASSWORD_LENGTH = 10

export function passwordProblems(value: string): string[] {
  const problems: string[] = []
  if (value.length < MIN_PASSWORD_LENGTH) {
    problems.push(`Use at least ${MIN_PASSWORD_LENGTH} characters.`)
  }
  if (!/[A-Za-z]/.test(value)) {
    problems.push('Include at least one letter.')
  }
  if (!/[0-9]/.test(value)) {
    problems.push('Include at least one number.')
  }
  return problems
}

function buildQuery(query: UserQuery): string {
  const params = new URLSearchParams()
  if (query.q?.trim()) {
    params.set('q', query.q.trim())
  }
  if (query.role) {
    params.set('role', query.role)
  }
  if (query.is_active !== undefined) {
    params.set('is_active', String(query.is_active))
  }
  if (query.page !== undefined) {
    params.set('page', String(query.page))
  }
  if (query.page_size !== undefined) {
    params.set('page_size', String(query.page_size))
  }
  const serialized = params.toString()
  return serialized ? `?${serialized}` : ''
}

export const usersApi = {
  list(query: UserQuery, signal?: AbortSignal): Promise<UserListResponse> {
    return apiRequest<UserListResponse>(`/admin/users${buildQuery(query)}`, {
      signal,
    })
  },
  get(userId: string, signal?: AbortSignal): Promise<ManagedUser> {
    return apiRequest<ManagedUser>(`/admin/users/${userId}`, { signal })
  },
  create(payload: UserCreateInput): Promise<ManagedUser> {
    return apiRequest<ManagedUser>('/admin/users', {
      method: 'POST',
      body: payload,
    })
  },
  update(userId: string, payload: UserUpdateInput): Promise<ManagedUser> {
    return apiRequest<ManagedUser>(`/admin/users/${userId}`, {
      method: 'PATCH',
      body: payload,
    })
  },
  resetPassword(userId: string, newPassword: string): Promise<ManagedUser> {
    return apiRequest<ManagedUser>(`/admin/users/${userId}/reset-password`, {
      method: 'POST',
      body: { new_password: newPassword },
    })
  },
  deactivate(userId: string): Promise<void> {
    return apiRequest<void>(`/admin/users/${userId}`, { method: 'DELETE' })
  },
  roles(signal?: AbortSignal): Promise<Role[]> {
    return apiRequest<Role[]>('/admin/roles', { signal })
  },
  permissions(signal?: AbortSignal): Promise<Permission[]> {
    return apiRequest<Permission[]>('/admin/permissions', { signal })
  },
}
