import {
  useState,
  type FormEvent,
} from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import {
  ArrowLeft,
  Eye,
  EyeOff,
  KeyRound,
  LoaderCircle,
  LockKeyhole,
  Mail,
  ShieldCheck,
  Smartphone,
  TriangleAlert,
} from 'lucide-react'

import { BrandMark } from '@/components/BrandMark'
import { useAuth } from '@/context/AuthContext'
import { ApiError } from '@/lib/api'

interface LoginFormState {
  identifier: string
  password: string
}

interface FormErrors {
  identifier?: string
  password?: string
}

function validate(form: LoginFormState): FormErrors {
  const errors: FormErrors = {}

  if (form.identifier.trim().length === 0) {
    errors.identifier = 'Enter your email address or Force Number.'
  }

  if (form.password.length === 0) {
    errors.password = 'Enter your password.'
  }

  return errors
}

function getRedirectPath(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'from' in state) {
    const from = (state as { from?: unknown }).from
    if (
      typeof from === 'string' &&
      from.startsWith('/') &&
      !from.startsWith('//') &&
      from !== '/login'
    ) {
      return from
    }
  }
  return '/'
}

export function LoginPage() {
  const {
    status,
    login,
    twoFactorPending,
    verifyTwoFactor,
    cancelTwoFactor,
  } = useAuth()
  const location = useLocation()
  const redirectTo = getRedirectPath(location.state)

  const [form, setForm] = useState<LoginFormState>({
    identifier: '',
    password: '',
  })
  const [errors, setErrors] = useState<FormErrors>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [code, setCode] = useState('')

  if (status === 'authenticated') {
    return <Navigate to={redirectTo} replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validate(form)
    setErrors(nextErrors)
    setSubmitError(null)

    if (Object.keys(nextErrors).length > 0) {
      return
    }

    setIsSubmitting(true)
    try {
      const identifier = form.identifier.trim()
      const outcome = await login(
        identifier.includes('@')
          ? { email: identifier, password: form.password }
          : { service_number: identifier, password: form.password },
      )
      if (outcome.twoFactorRequired) {
        setCode('')
      }
    } catch (error) {
      setSubmitError(
        error instanceof ApiError
          ? error.message
          : 'Sign-in failed. Please try again.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleVerify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitError(null)

    if (code.length !== 6) {
      setSubmitError('Enter the six-digit code from your authenticator app.')
      return
    }

    setIsSubmitting(true)
    try {
      await verifyTwoFactor(code)
    } catch (error) {
      setSubmitError(
        error instanceof ApiError
          ? error.message
          : 'Verification failed. Please try again.',
      )
      setCode('')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-svh bg-cream-50">
      <aside className="relative hidden w-[46%] flex-col overflow-hidden bg-forest-950 p-12 lg:flex xl:p-16">
        <div className="pointer-events-none absolute -left-40 top-1/4 h-[34rem] w-[34rem] rounded-full bg-forest-600/30 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 right-0 h-80 w-80 rounded-full bg-gold-600/10 blur-3xl" />
        <div className="ocms-grid-pattern pointer-events-none absolute inset-0 opacity-60" />
        <div className="absolute inset-y-0 right-0 w-px bg-gradient-to-b from-transparent via-gold-500/40 to-transparent" />

        <div className="relative z-10 flex h-full flex-col">
          <div className="flex items-center gap-3.5">
            <BrandMark className="h-12 w-12" />
            <div>
              <p className="font-display text-xl font-semibold uppercase tracking-[0.16em] text-cream-50">
                Nigerian Army Headquarters
              </p>
              <p className="text-[11px] font-medium uppercase tracking-[0.22em] text-gold-400">
                Department of Army Training · DAT
              </p>
            </div>
          </div>

          <div className="mt-auto max-w-xl py-16">
            <div className="h-px w-16 bg-gold-500" />
            <h1 className="mt-6 font-display text-5xl font-semibold leading-[1.05] text-cream-50 xl:text-6xl">
              Officers Courses Nomination System
            </h1>
            <p className="mt-5 max-w-md text-sm leading-7 text-cream-200/75">
              A centralized command workspace for nominating officers to
              courses, tracking attendance, and coordinating training across
              the Nigerian Army.
            </p>

            <dl className="mt-10 grid gap-4 sm:grid-cols-2">
              {[
                {
                  icon: ShieldCheck,
                  title: 'Role-based access',
                  text: 'Seven command roles with explicit permissions.',
                },
                {
                  icon: LockKeyhole,
                  title: 'Hardened sessions',
                  text: 'Short-lived tokens in secure, HttpOnly cookies.',
                },
              ].map(({ icon: Icon, title, text }) => (
                <div
                  key={title}
                  className="rounded-lg border border-cream-200/10 bg-white/[0.03] p-4 backdrop-blur-sm"
                >
                  <Icon className="h-5 w-5 text-gold-400" aria-hidden="true" />
                  <dt className="mt-3 text-sm font-semibold text-cream-100">
                    {title}
                  </dt>
                  <dd className="mt-1 text-xs leading-5 text-cream-200/60">
                    {text}
                  </dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="flex items-center justify-between border-t border-cream-200/10 pt-5 text-[10px] uppercase tracking-[0.22em] text-cream-200/50">
            <span>For official use only</span>
            <span>OCMS · Alpha</span>
          </div>
        </div>
      </aside>

      <main className="flex flex-1 items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <BrandMark className="h-11 w-11" />
            <div>
              <p className="font-display text-lg font-semibold uppercase tracking-[0.14em] text-forest-900">
                Nigerian Army Headquarters
              </p>
              <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-gold-600">
                Department of Army Training · DAT
              </p>
            </div>
          </div>

          <section className="relative overflow-hidden rounded-2xl border border-cream-200 bg-white p-6 shadow-[0_24px_60px_-32px_rgba(6,26,19,0.35)] sm:p-8">
            <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-forest-800 via-military-500 to-gold-500" />

            <p className="ocms-eyebrow">
              {twoFactorPending ? 'Second factor' : 'Secure access'}
            </p>
            <h2 className="mt-2 font-display text-3xl font-semibold tracking-tight text-forest-900">
              {twoFactorPending ? 'Verify your identity' : 'Sign in to OCMS'}
            </h2>
            <p className="mt-2 text-sm leading-6 text-ink-600">
              {twoFactorPending
                ? 'Enter the six-digit code from your authenticator app to finish signing in.'
                : 'Use your authorised service account to access the command workspace.'}
            </p>

            {!twoFactorPending ? (
            <form
              className="mt-7 space-y-5"
              onSubmit={handleSubmit}
              noValidate
            >
              <div>
                <label htmlFor="identifier" className="ocms-label">
                  Email address or Force Number
                </label>
                <div className="relative">
                  <Mail
                    className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500"
                    aria-hidden="true"
                  />
                  <input
                    id="identifier"
                    name="identifier"
                    type="text"
                    autoComplete="username"
                    autoFocus
                    disabled={isSubmitting}
                    value={form.identifier}
                    onChange={(event) => {
                      setForm((current) => ({
                        ...current,
                        identifier: event.target.value,
                      }))
                      setErrors((current) => ({
                        ...current,
                        identifier: undefined,
                      }))
                    }}
                    aria-invalid={errors.identifier !== undefined}
                    aria-describedby={
                      errors.identifier ? 'identifier-error' : undefined
                    }
                    className={`ocms-input pl-10 ${errors.identifier ? 'ocms-input-invalid' : ''}`}
                    placeholder="name@unit.mil.ng or Force Number"
                  />
                </div>
                {errors.identifier ? (
                  <p
                    id="identifier-error"
                    className="mt-1.5 text-xs font-medium text-red-600"
                  >
                    {errors.identifier}
                  </p>
                ) : null}
              </div>

              <div>
                <label htmlFor="password" className="ocms-label">
                  Password
                </label>
                <div className="relative">
                  <KeyRound
                    className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500"
                    aria-hidden="true"
                  />
                  <input
                    id="password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    disabled={isSubmitting}
                    value={form.password}
                    onChange={(event) => {
                      setForm((current) => ({
                        ...current,
                        password: event.target.value,
                      }))
                      setErrors((current) => ({
                        ...current,
                        password: undefined,
                      }))
                    }}
                    aria-invalid={errors.password !== undefined}
                    aria-describedby={
                      errors.password ? 'password-error' : undefined
                    }
                    className={`ocms-input px-10 ${errors.password ? 'ocms-input-invalid' : ''}`}
                    placeholder="Enter your password"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((current) => !current)}
                    className="absolute right-2 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800"
                    aria-label={
                      showPassword ? 'Hide password' : 'Show password'
                    }
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
                {errors.password ? (
                  <p
                    id="password-error"
                    className="mt-1.5 text-xs font-medium text-red-600"
                  >
                    {errors.password}
                  </p>
                ) : null}
              </div>

              {submitError ? (
                <div
                  role="alert"
                  className="flex gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-xs leading-5 text-red-800"
                >
                  <TriangleAlert
                    className="mt-0.5 h-4 w-4 shrink-0 text-red-600"
                    aria-hidden="true"
                  />
                  <span>{submitError}</span>
                </div>
              ) : null}

              <button
                type="submit"
                disabled={isSubmitting}
                className="ocms-btn-primary w-full py-3"
              >
                {isSubmitting ? (
                  <>
                    <LoaderCircle
                      className="h-4 w-4 animate-spin"
                      aria-hidden="true"
                    />
                    Verifying credentials
                  </>
                ) : (
                  <>
                    <LockKeyhole className="h-4 w-4" aria-hidden="true" />
                    Sign in securely
                  </>
                )}
              </button>
            </form>
            ) : (
            <form className="mt-7 space-y-5" onSubmit={handleVerify} noValidate>
              <div>
                <label htmlFor="otp" className="ocms-label">
                  Authenticator code
                </label>
                <div className="relative">
                  <Smartphone
                    className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500"
                    aria-hidden="true"
                  />
                  <input
                    id="otp"
                    name="otp"
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    maxLength={6}
                    autoFocus
                    disabled={isSubmitting}
                    value={code}
                    onChange={(event) =>
                      setCode(event.target.value.replace(/\D/g, '').slice(0, 6))
                    }
                    className="ocms-input pl-10 text-center text-xl font-semibold tracking-[0.5em] tabular-nums"
                    placeholder="000000"
                    aria-describedby="otp-hint"
                  />
                </div>
                <p id="otp-hint" className="mt-1.5 text-xs leading-5 text-ink-500">
                  Codes rotate every 30 seconds. Each code can be used once.
                </p>
              </div>

              {submitError ? (
                <div
                  role="alert"
                  className="flex gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-xs leading-5 text-red-800"
                >
                  <TriangleAlert
                    className="mt-0.5 h-4 w-4 shrink-0 text-red-600"
                    aria-hidden="true"
                  />
                  <span>{submitError}</span>
                </div>
              ) : null}

              <button
                type="submit"
                disabled={isSubmitting}
                className="ocms-btn-primary w-full py-3"
              >
                {isSubmitting ? (
                  <>
                    <LoaderCircle
                      className="h-4 w-4 animate-spin"
                      aria-hidden="true"
                    />
                    Checking your code
                  </>
                ) : (
                  <>
                    <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                    Verify and continue
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={() => {
                  setSubmitError(null)
                  setCode('')
                  cancelTwoFactor()
                }}
                disabled={isSubmitting}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800 disabled:opacity-60"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Use a different account
              </button>
            </form>
            )}

            <p className="mt-6 border-t border-cream-200 pt-4 text-center text-xs leading-5 text-ink-500">
              Authorised personnel only. Contact your unit training officer if
              you require account provisioning.
            </p>
          </section>

          <p className="mt-6 text-center text-[10px] uppercase tracking-[0.2em] text-ink-500">
            Department of Army Training · OCMS · Alpha
          </p>
        </div>
      </main>
    </div>
  )
}
