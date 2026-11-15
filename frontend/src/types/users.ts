import type { User } from '@/types/auth'

export type ManagedUser = User

export interface UserListResponse {
  items: ManagedUser[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface UserQuery {
  q?: string
  role?: string
  is_active?: boolean
  page?: number
  page_size?: number
}

export interface UserCreateInput {
  email: string
  password: string
  first_name: string
  last_name: string
  rank?: string | null
  service_number?: string | null
  phone?: string | null
  role_ids: string[]
}

export interface UserUpdateInput {
  email?: string
  first_name?: string
  last_name?: string
  rank?: string | null
  service_number?: string | null
  phone?: string | null
  is_active?: boolean
  role_ids?: string[]
}
