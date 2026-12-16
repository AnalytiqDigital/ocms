export interface Permission {
  id: string
  code: string
  name: string
  group_name: string
  description: string
}

export interface Role {
  id: string
  code: string
  name: string
  description: string
  is_system: boolean
  permissions: Permission[]
  permission_codes: string[]
}

export interface User {
  id: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  rank: string | null
  service_number: string | null
  phone: string | null
  is_active: boolean
  last_login_at: string | null
  created_at: string
  two_factor_enabled: boolean
  roles: Role[]
  permissions: string[]
}

export type LoginCredentials =
  | {
      email: string
      password: string
    }
  | {
      service_number: string
      password: string
    }

export interface LoginResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  idle_timeout_seconds: number
  two_factor_enrollment_required: boolean
  user: User
}

export interface TwoFactorRequired {
  status: '2fa_required'
  challenge_token: string
  expires_in: number
}

export type LoginResult = LoginResponse | TwoFactorRequired

export interface TwoFactorLoginPayload {
  challenge_token: string
  code: string
}

export interface TwoFactorSetup {
  secret: string
  otpauth_uri: string
  qr_code: string
}

export interface TwoFactorDisablePayload {
  password: string
  code: string
}

export interface SessionInfo {
  idle_timeout_seconds: number
  absolute_expires_at: string
  ip_binding: boolean
  two_factor_enabled: boolean
  two_factor_enrollment_required: boolean
}
