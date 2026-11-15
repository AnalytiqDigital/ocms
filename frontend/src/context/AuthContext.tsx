import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'

import {
  ApiError,
  authApi,
  isTwoFactorRequired,
  UNAUTHORIZED_EVENT,
} from '@/lib/api'
import {
  DEFAULT_IDLE_SECONDS,
  refreshIntervalMs,
  remainingSeconds,
} from '@/lib/session'
import type { LoginCredentials, User } from '@/types/auth'

type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export interface LoginOutcome {
  twoFactorRequired: boolean
}

interface SessionSnapshot {
  idle_timeout_seconds: number
  expires_in: number
  two_factor_enrollment_required?: boolean
}

interface AuthContextValue {
  status: AuthStatus
  user: User | null
  login: (credentials: LoginCredentials) => Promise<LoginOutcome>
  verifyTwoFactor: (code: string) => Promise<void>
  cancelTwoFactor: () => void
  twoFactorPending: boolean
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
  enrollmentRequired: boolean
  idleTimeoutSeconds: number
  secondsRemaining: number
  extendSession: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

const ACTIVITY_EVENTS = [
  'pointerdown',
  'keydown',
  'mousemove',
  'touchstart',
  'scroll',
] as const

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<User | null>(null)
  const [challengeToken, setChallengeToken] = useState<string | null>(null)
  const [enrollmentRequired, setEnrollmentRequired] = useState(false)
  const [idleTimeoutSeconds, setIdleTimeoutSeconds] = useState(
    DEFAULT_IDLE_SECONDS,
  )
  const [secondsRemaining, setSecondsRemaining] = useState(0)

  const statusRef = useRef<AuthStatus>('loading')
  const deadlineRef = useRef<number | null>(null)
  const absoluteDeadlineRef = useRef<number | null>(null)
  const lastRefreshRef = useRef(0)
  const refreshingRef = useRef(false)
  const loggingOutRef = useRef(false)

  useEffect(() => {
    statusRef.current = status
  }, [status])

  const clearSession = useCallback(() => {
    deadlineRef.current = null
    absoluteDeadlineRef.current = null
    lastRefreshRef.current = 0
    setChallengeToken(null)
    setEnrollmentRequired(false)
    setSecondsRemaining(0)
    setUser(null)
    setStatus('anonymous')
  }, [])

  const capDeadline = useCallback((deadline: number) => {
    const absolute = absoluteDeadlineRef.current
    return absolute === null ? deadline : Math.min(deadline, absolute)
  }, [])

  const applySession = useCallback(
    (snapshot: SessionSnapshot) => {
      const idle =
        snapshot.idle_timeout_seconds > 0
          ? snapshot.idle_timeout_seconds
          : snapshot.expires_in
      const now = Date.now()
      const deadline = capDeadline(now + idle * 1000)

      lastRefreshRef.current = now
      deadlineRef.current = deadline
      setIdleTimeoutSeconds(idle)
      setSecondsRemaining(remainingSeconds(deadline, now))
      if (typeof snapshot.two_factor_enrollment_required === 'boolean') {
        setEnrollmentRequired(snapshot.two_factor_enrollment_required)
      }
    },
    [capDeadline],
  )

  const applySessionInfo = useCallback(
    (info: Awaited<ReturnType<typeof authApi.session>>) => {
      const now = Date.now()
      const absolute = new Date(info.absolute_expires_at).getTime()
      absoluteDeadlineRef.current = Number.isNaN(absolute) ? null : absolute
      const deadline = capDeadline(now + info.idle_timeout_seconds * 1000)

      deadlineRef.current = deadline
      setIdleTimeoutSeconds(info.idle_timeout_seconds)
      setEnrollmentRequired(info.two_factor_enrollment_required)
      setSecondsRemaining(remainingSeconds(deadline, now))
    },
    [capDeadline],
  )

  const logout = useCallback(async () => {
    if (loggingOutRef.current) {
      return
    }
    loggingOutRef.current = true
    try {
      await authApi.logout()
    } catch {
      // The cookie may already be expired or the API unreachable.
    } finally {
      clearSession()
      loggingOutRef.current = false
    }
  }, [clearSession])

  const extendSession = useCallback(async () => {
    if (statusRef.current !== 'authenticated' || refreshingRef.current) {
      return
    }
    refreshingRef.current = true
    try {
      applySession(await authApi.refreshSession())
    } catch (error) {
      // A 401 already clears the session through the global event; anything
      // else is transient and the next activity will retry.
      if (error instanceof ApiError && error.status === 401) {
        clearSession()
      }
    } finally {
      refreshingRef.current = false
    }
  }, [applySession, clearSession])

  const noteActivity = useCallback(() => {
    if (statusRef.current !== 'authenticated') {
      return
    }
    const now = Date.now()
    const deadline = capDeadline(now + idleTimeoutSeconds * 1000)
    deadlineRef.current = deadline
    setSecondsRemaining(remainingSeconds(deadline, now))

    if (
      now - lastRefreshRef.current >=
      refreshIntervalMs(idleTimeoutSeconds)
    ) {
      void extendSession()
    }
  }, [capDeadline, extendSession, idleTimeoutSeconds])

  const login = useCallback(
    async (credentials: LoginCredentials): Promise<LoginOutcome> => {
      const result = await authApi.login(credentials)
      if (isTwoFactorRequired(result)) {
        // The password was accepted but no session exists yet; the cookie was
        // cleared by the server, so drop anything held locally too.
        setChallengeToken(result.challenge_token)
        setUser(null)
        setStatus('anonymous')
        return { twoFactorRequired: true }
      }

      setChallengeToken(null)
      setUser(result.user)
      setStatus('authenticated')
      applySession(result)
      return { twoFactorRequired: false }
    },
    [applySession],
  )

  const verifyTwoFactor = useCallback(
    async (code: string) => {
      if (challengeToken === null) {
        throw new ApiError(
          'The verification window has closed. Sign in again.',
          400,
        )
      }
      const response = await authApi.loginTwoFactor({
        challenge_token: challengeToken,
        code,
      })
      setChallengeToken(null)
      setUser(response.user)
      setStatus('authenticated')
      applySession(response)
    },
    [applySession, challengeToken],
  )

  const cancelTwoFactor = useCallback(() => {
    setChallengeToken(null)
  }, [])

  const refreshUser = useCallback(async () => {
    const [currentUser, info] = await Promise.all([
      authApi.me(),
      authApi.session().catch(() => null),
    ])
    setUser(currentUser)
    if (info !== null) {
      applySessionInfo(info)
    }
  }, [applySessionInfo])

  useEffect(() => {
    let active = true

    Promise.all([authApi.me(), authApi.session().catch(() => null)])
      .then(([currentUser, info]) => {
        if (!active) return
        setUser(currentUser)
        setStatus('authenticated')
        if (info !== null) {
          applySessionInfo(info)
        } else {
          const now = Date.now()
          deadlineRef.current = now + DEFAULT_IDLE_SECONDS * 1000
          setSecondsRemaining(DEFAULT_IDLE_SECONDS)
        }
      })
      .catch(() => {
        if (!active) return
        clearSession()
      })

    return () => {
      active = false
    }
  }, [applySessionInfo, clearSession])

  useEffect(() => {
    if (status !== 'authenticated') {
      return
    }

    let last = 0
    const handleActivity = () => {
      const now = Date.now()
      // Mouse movement fires continuously; sample it to keep React quiet.
      if (now - last < 2_000) {
        return
      }
      last = now
      noteActivity()
    }
    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        noteActivity()
      }
    }

    ACTIVITY_EVENTS.forEach((event) =>
      window.addEventListener(event, handleActivity, { passive: true }),
    )
    document.addEventListener('visibilitychange', handleVisibility)

    return () => {
      ACTIVITY_EVENTS.forEach((event) =>
        window.removeEventListener(event, handleActivity),
      )
      document.removeEventListener('visibilitychange', handleVisibility)
    }
  }, [status, noteActivity])

  useEffect(() => {
    if (status !== 'authenticated') {
      return
    }

    const tick = () => {
      const deadline = deadlineRef.current
      if (deadline === null) {
        return
      }
      const remaining = remainingSeconds(deadline, Date.now())
      setSecondsRemaining(remaining)
      if (remaining <= 0) {
        void logout()
      }
    }

    tick()
    const timer = window.setInterval(tick, 1_000)
    return () => window.clearInterval(timer)
  }, [status, logout])

  useEffect(() => {
    window.addEventListener(UNAUTHORIZED_EVENT, clearSession)
    return () => {
      window.removeEventListener(UNAUTHORIZED_EVENT, clearSession)
    }
  }, [clearSession])

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      login,
      verifyTwoFactor,
      cancelTwoFactor,
      twoFactorPending: challengeToken !== null,
      logout,
      refreshUser,
      enrollmentRequired,
      idleTimeoutSeconds,
      secondsRemaining,
      extendSession,
    }),
    [
      status,
      user,
      login,
      verifyTwoFactor,
      cancelTwoFactor,
      challengeToken,
      logout,
      refreshUser,
      enrollmentRequired,
      idleTimeoutSeconds,
      secondsRemaining,
      extendSession,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (context === null) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
