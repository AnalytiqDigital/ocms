import { apiRequest } from '@/lib/api'
import type {
  AuditActionType,
  AuditLogFilters,
  AuditLogListResponse,
} from '@/types/audit'

const ACTION_LABELS: Record<string, string> = {
  'auth.login': 'Signed in',
  'officer.created': 'Officer created',
  'officer.updated': 'Officer updated',
  'officer.archived': 'Officer archived',
  'officer.promoted': 'Officer promoted',
  'nomination.created': 'Nomination created',
  'nomination.submitted': 'Nomination submitted',
  'nomination.review_started': 'Review started',
  'nomination.recommended': 'Nomination recommended',
  'nomination.approved': 'Nomination approved',
  'nomination.rejected': 'Nomination rejected',
  'nomination.returned': 'Nomination returned',
  'nomination.withdrawn': 'Nomination withdrawn',
  'nomination.override_injected': 'Override injection',
  'nomination.override_removed': 'Override removal',
  'eligibility.exception_approved': 'Eligibility exception',
  'user.created': 'User created',
  'user.updated': 'User updated',
  'user.deactivated': 'User deactivated',
  'user.password_reset': 'Password reset',
  'settings.updated': 'Settings updated',
}

const ACTION_TONES: Record<string, string> = {
  'officer.archived': 'bg-amber-50 text-amber-800 ring-amber-600/20',
  'officer.promoted': 'bg-emerald-50 text-emerald-800 ring-emerald-600/20',
  'nomination.approved': 'bg-emerald-50 text-emerald-800 ring-emerald-600/20',
  'nomination.rejected': 'bg-red-50 text-red-800 ring-red-600/20',
  'nomination.returned': 'bg-amber-50 text-amber-800 ring-amber-600/20',
  'nomination.override_injected': 'bg-gold-200/60 text-forest-900 ring-gold-600/30',
  'nomination.override_removed': 'bg-red-50 text-red-800 ring-red-600/20',
  'eligibility.exception_approved': 'bg-gold-200/60 text-forest-900 ring-gold-600/30',
  'user.deactivated': 'bg-red-50 text-red-800 ring-red-600/20',
  'user.password_reset': 'bg-amber-50 text-amber-800 ring-amber-600/20',
}

const DEFAULT_TONE = 'bg-cream-100 text-forest-800 ring-forest-700/15'

export function auditActionLabel(actionType: string): string {
  if (ACTION_LABELS[actionType]) {
    return ACTION_LABELS[actionType]
  }
  return actionType
    .replace(/[._]/g, ' ')
    .replace(/\b\w/g, (character) => character.toUpperCase())
}

export function auditActionTone(actionType: string): string {
  return ACTION_TONES[actionType] ?? DEFAULT_TONE
}

function toQueryString(filters: AuditLogFilters): string {
  const params = new URLSearchParams()
  if (filters.q) params.set('q', filters.q)
  if (filters.action_type) params.set('action_type', filters.action_type)
  if (filters.user_id) params.set('user_id', filters.user_id)
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  if (filters.page && filters.page > 1) params.set('page', String(filters.page))
  if (filters.page_size) params.set('page_size', String(filters.page_size))
  return params.toString()
}

export const auditApi = {
  list(
    filters: AuditLogFilters,
    signal?: AbortSignal,
  ): Promise<AuditLogListResponse> {
    const query = toQueryString(filters)
    return apiRequest<AuditLogListResponse>(
      query ? `/audit-logs?${query}` : '/audit-logs',
      { signal },
    )
  },
  actionTypes(signal?: AbortSignal): Promise<AuditActionType[]> {
    return apiRequest<AuditActionType[]>('/audit-logs/action-types', { signal })
  },
  exportPath(filters: AuditLogFilters, format: 'csv' | 'pdf'): string {
    const query = toQueryString({
      ...filters,
      page: undefined,
      page_size: undefined,
    })
    return query
      ? `/audit-logs/export?${query}&format=${format}`
      : `/audit-logs/export?format=${format}`
  },
}
