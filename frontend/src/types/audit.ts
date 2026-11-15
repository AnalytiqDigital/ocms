export interface AuditLogEntry {
  id: string
  user_id: string | null
  actor_name: string
  actor_role: string
  action_type: string
  target_entity: string
  description: string
  timestamp: string
}

export interface AuditLogListResponse {
  items: AuditLogEntry[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface AuditActionType {
  action_type: string
  count: number
}

export interface AuditLogFilters {
  q?: string
  action_type?: string
  user_id?: string
  date_from?: string
  date_to?: string
  page?: number
  page_size?: number
}
