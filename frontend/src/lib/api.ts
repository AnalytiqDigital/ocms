import type {
  LoginCredentials,
  LoginResponse,
  LoginResult,
  SessionInfo,
  TwoFactorDisablePayload,
  TwoFactorLoginPayload,
  TwoFactorRequired,
  TwoFactorSetup,
  User,
} from '@/types/auth'

export const UNAUTHORIZED_EVENT = 'ocms:unauthorized'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '/api/v1').replace(
  /\/$/,
  '',
)

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown
  /**
   * A 401 from the sign-in and step-up endpoints means "these credentials or
   * this code are wrong", not "your session ended". Those calls opt out so the
   * global logout handler does not tear down the half-finished login.
   */
  notifyUnauthorized?: boolean
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

export function apiUrl(path: string): string {
  return `${API_BASE_URL}${path}`
}

async function extractErrorMessage(response: Response): Promise<string> {
  try {
    const payload: unknown = await response.json()
    if (isRecord(payload)) {
      if (typeof payload.detail === 'string') {
        return payload.detail
      }
      if (Array.isArray(payload.detail) && payload.detail.length > 0) {
        const first: unknown = payload.detail[0]
        if (isRecord(first) && typeof first.msg === 'string') {
          const location = Array.isArray(first.loc)
            ? first.loc.filter((part) => part !== 'body').join('.')
            : ''
          return location ? `${location}: ${first.msg}` : first.msg
        }
      }
    }
  } catch {
    // The response body was empty or not JSON; use the generic message below.
  }
  return 'The request could not be completed. Please try again.'
}

async function performRequest<T>(
  path: string,
  init: RequestInit,
  notifyUnauthorized = true,
): Promise<T> {
  let response: Response
  try {
    response = await fetch(apiUrl(path), {
      credentials: 'include',
      ...init,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw error
    }
    throw new ApiError(
      'Unable to reach the OCMS service. Check your connection and try again.',
      0,
    )
  }

  if (!response.ok) {
    const message = await extractErrorMessage(response)
    if (response.status === 401 && notifyUnauthorized) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
    }
    throw new ApiError(message, response.status)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { body, headers, notifyUnauthorized = true, ...rest } = options
  const requestHeaders = new Headers(headers)
  requestHeaders.set('Accept', 'application/json')
  if (body !== undefined) {
    requestHeaders.set('Content-Type', 'application/json')
  }

  return performRequest<T>(
    path,
    {
      ...rest,
      headers: requestHeaders,
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    },
    notifyUnauthorized,
  )
}

export async function apiUpload<T>(path: string, formData: FormData): Promise<T> {
  const headers = new Headers()
  headers.set('Accept', 'application/json')

  return performRequest<T>(path, {
    method: 'POST',
    headers,
    body: formData,
  })
}

export interface PagedResult<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

/** Walk every page of a paginated endpoint so a selector never truncates. */
export async function fetchAllPages<T>(
  loadPage: (page: number) => Promise<PagedResult<T>>,
  signal?: AbortSignal,
): Promise<{ items: T[]; total: number }> {
  const first = await loadPage(1)
  const items = [...first.items]
  for (let page = 2; page <= first.pages; page += 1) {
    signal?.throwIfAborted()
    const next = await loadPage(page)
    items.push(...next.items)
  }
  return { items, total: first.total }
}


export async function downloadFile(
  path: string,
  fallbackName: string,
): Promise<void> {
  let response: Response
  try {
    response = await fetch(apiUrl(path), { credentials: 'include' })
  } catch {
    throw new ApiError(
      'Unable to reach the OCMS service. Check your connection and try again.',
      0,
    )
  }

  if (!response.ok) {
    const message = await extractErrorMessage(response)
    if (response.status === 401) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
    }
    throw new ApiError(message, response.status)
  }

  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const filename = /filename="?([^";]+)"?/i.exec(disposition)?.[1] ?? fallbackName
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export const authApi = {
  login(credentials: LoginCredentials): Promise<LoginResult> {
    return apiRequest<LoginResult>('/auth/login', {
      method: 'POST',
      body: credentials,
      notifyUnauthorized: false,
    })
  },
  loginTwoFactor(payload: TwoFactorLoginPayload): Promise<LoginResponse> {
    return apiRequest<LoginResponse>('/auth/login/2fa', {
      method: 'POST',
      body: payload,
      notifyUnauthorized: false,
    })
  },
  me(): Promise<User> {
    return apiRequest<User>('/auth/me')
  },
  session(): Promise<SessionInfo> {
    return apiRequest<SessionInfo>('/auth/session')
  },
  refreshSession(): Promise<LoginResponse> {
    return apiRequest<LoginResponse>('/auth/session/refresh', {
      method: 'POST',
    })
  },
  setupTwoFactor(): Promise<TwoFactorSetup> {
    return apiRequest<TwoFactorSetup>('/auth/2fa/setup', { method: 'POST' })
  },
  enableTwoFactor(code: string): Promise<void> {
    return apiRequest<void>('/auth/2fa/enable', {
      method: 'POST',
      body: { code },
    })
  },
  disableTwoFactor(payload: TwoFactorDisablePayload): Promise<void> {
    return apiRequest<void>('/auth/2fa/disable', {
      method: 'POST',
      body: payload,
    })
  },
  logout(): Promise<void> {
    return apiRequest<void>('/auth/logout', { method: 'POST' })
  },
}

export function isTwoFactorRequired(
  result: LoginResult,
): result is TwoFactorRequired {
  return 'challenge_token' in result
}

