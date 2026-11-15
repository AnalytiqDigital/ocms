import { useState, type FormEvent } from 'react'
import {
  CheckCircle2,
  KeyRound,
  LoaderCircle,
  Lock,
  ShieldCheck,
  ShieldOff,
  Smartphone,
  TriangleAlert,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { useAuth } from '@/context/AuthContext'
import { ApiError, authApi } from '@/lib/api'
import type { TwoFactorSetup } from '@/types/auth'

interface TwoFactorDialogProps {
  onClose: () => void
}

type SetupStep = 'idle' | 'scanning' | 'enabled'

function normalizeCode(value: string): string {
  return value.replace(/\D/g, '').slice(0, 6)
}

function groupSecret(secret: string): string {
  return secret.replace(/(.{4})/g, '$1 ').trim()
}

function messageFor(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback
}

function CodeField({
  id,
  value,
  onChange,
  disabled,
  autoFocus,
}: {
  id: string
  value: string
  onChange: (value: string) => void
  disabled: boolean
  autoFocus?: boolean
}) {
  return (
    <input
      id={id}
      name={id}
      type="text"
      inputMode="numeric"
      autoComplete="one-time-code"
      maxLength={6}
      autoFocus={autoFocus}
      disabled={disabled}
      value={value}
      onChange={(event) => onChange(normalizeCode(event.target.value))}
      placeholder="000000"
      aria-label="Six-digit authenticator code"
      className="ocms-input w-full text-center text-lg font-semibold tracking-[0.5em] tabular-nums"
    />
  )
}

function StatusBadge({ enabled }: { enabled: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.12em] ${
        enabled
          ? 'bg-emerald-100 text-emerald-800'
          : 'bg-amber-100 text-amber-800'
      }`}
    >
      {enabled ? (
        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
      ) : (
        <ShieldOff className="h-3.5 w-3.5" aria-hidden="true" />
      )}
      {enabled ? 'Active' : 'Not enrolled'}
    </span>
  )
}

export function TwoFactorDialog({ onClose }: TwoFactorDialogProps) {
  const { user, refreshUser } = useAuth()
  const [step, setStep] = useState<SetupStep>('idle')
  const [setup, setSetup] = useState<TwoFactorSetup | null>(null)
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  if (user === null) {
    return null
  }

  const enabled = user.two_factor_enabled

  async function handleStartSetup() {
    setBusy(true)
    setError(null)
    try {
      setSetup(await authApi.setupTwoFactor())
      setCode('')
      setStep('scanning')
    } catch (cause) {
      setError(
        messageFor(cause, 'The enrolment could not be started. Try again.'),
      )
    } finally {
      setBusy(false)
    }
  }

  async function handleEnable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (code.length !== 6) {
      setError('Enter the six-digit code shown in your authenticator app.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await authApi.enableTwoFactor(code)
      await refreshUser()
      setNotice(
        'Two-factor authentication is active. You will be asked for a code at every sign-in.',
      )
      setStep('enabled')
    } catch (cause) {
      setError(messageFor(cause, 'The code could not be verified.'))
    } finally {
      setBusy(false)
    }
  }

  async function handleDisable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (code.length !== 6 || password.length === 0) {
      setError('Enter your current password and a six-digit code.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await authApi.disableTwoFactor({ password, code })
      await refreshUser()
      setPassword('')
      setCode('')
      setNotice(
        'Two-factor authentication is switched off for this account.',
      )
    } catch (cause) {
      setError(messageFor(cause, 'The request was rejected.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal
      eyebrow="Account security"
      title="Two-factor authentication"
      description="Protect privileged actions with a time-based code from your authenticator app."
      width="md"
      onClose={onClose}
    >
      <div className="flex items-center justify-between rounded-lg border border-cream-200 bg-cream-50/70 px-4 py-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-ink-500">
            Authenticator
          </p>
          <p className="mt-1 text-sm font-medium text-forest-900">
            {user.email}
          </p>
        </div>
        <StatusBadge enabled={enabled} />
      </div>

      {notice ? (
        <div
          role="status"
          className="mt-4 flex gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-3 text-xs leading-5 text-emerald-900"
        >
          <CheckCircle2
            className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
            aria-hidden="true"
          />
          <span>{notice}</span>
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="mt-4 flex gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-xs leading-5 text-red-800"
        >
          <TriangleAlert
            className="mt-0.5 h-4 w-4 shrink-0 text-red-600"
            aria-hidden="true"
          />
          <span>{error}</span>
        </div>
      ) : null}

      {enabled ? (
        <form className="mt-5 space-y-4" onSubmit={handleDisable}>
          <p className="text-sm leading-6 text-ink-600">
            Switch off the second factor for this account. You must confirm with
            your password and a current code.
          </p>
          <div>
            <label htmlFor="disable-password" className="ocms-label">
              Current password
            </label>
            <div className="relative">
              <Lock
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500"
                aria-hidden="true"
              />
              <input
                id="disable-password"
                name="disable-password"
                type="password"
                autoComplete="current-password"
                disabled={busy}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="ocms-input pl-10"
                placeholder="Enter your password"
              />
            </div>
          </div>
          <div>
            <label htmlFor="disable-code" className="ocms-label">
              Authenticator code
            </label>
            <CodeField
              id="disable-code"
              value={code}
              onChange={setCode}
              disabled={busy}
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm font-semibold text-red-700 transition-colors hover:border-red-300 hover:bg-red-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {busy ? (
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <ShieldOff className="h-4 w-4" aria-hidden="true" />
            )}
            Disable two-factor authentication
          </button>
          {user.roles.some((role) =>
            ['super_admin', 'course_admin', 'approving_authority'].includes(
              role.code,
            ),
          ) ? (
            <p className="text-[11px] leading-5 text-ink-500">
              Command policy may require this account to keep a second factor
              enrolled. If it does, the server will reject the request.
            </p>
          ) : null}
        </form>
      ) : step === 'scanning' && setup !== null ? (
        <form className="mt-5 space-y-4" onSubmit={handleEnable}>
          <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-start">
            <img
              src={setup.qr_code}
              alt="Authenticator QR code for this account"
              className="h-40 w-40 shrink-0 rounded-lg border border-cream-200 bg-white p-1.5"
            />
            <div className="min-w-0 flex-1">
              <p className="flex items-center gap-2 text-sm font-semibold text-forest-900">
                <Smartphone className="h-4 w-4 text-forest-700" aria-hidden="true" />
                Scan with your authenticator
              </p>
              <p className="mt-1 text-xs leading-5 text-ink-600">
                Open Google Authenticator, Microsoft Authenticator, or any TOTP
                app and scan the code.
              </p>
              <p className="mt-3 text-[10px] font-semibold uppercase tracking-[0.14em] text-ink-500">
                Manual entry key
              </p>
              <p className="mt-1 break-all rounded-md border border-cream-200 bg-cream-50 px-2.5 py-2 font-mono text-xs text-forest-900">
                {groupSecret(setup.secret)}
              </p>
              <p className="mt-2 text-[11px] leading-5 text-ink-500">
                Keep this key private. Anyone with it can generate valid codes.
              </p>
            </div>
          </div>

          <div>
            <label htmlFor="enable-code" className="ocms-label">
              Enter the six-digit code to activate
            </label>
            <CodeField
              id="enable-code"
              value={code}
              onChange={setCode}
              disabled={busy}
              autoFocus
            />
          </div>

          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                setSetup(null)
                setCode('')
                setError(null)
                setStep('idle')
              }}
              disabled={busy}
              className="ocms-btn-secondary flex-1 py-2.5"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy}
              className="ocms-btn-primary flex-[1.4] py-2.5"
            >
              {busy ? (
                <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              )}
              Activate two-factor
            </button>
          </div>
        </form>
      ) : (
        <div className="mt-5 space-y-4">
          <ul className="space-y-3 text-sm leading-6 text-ink-600">
            <li className="flex gap-2.5">
              <KeyRound className="mt-1 h-4 w-4 shrink-0 text-forest-700" aria-hidden="true" />
              Sign-in requires your password plus a rotating six-digit code.
            </li>
            <li className="flex gap-2.5">
              <ShieldCheck className="mt-1 h-4 w-4 shrink-0 text-forest-700" aria-hidden="true" />
              Each code can be used once; replayed codes are rejected.
            </li>
            <li className="flex gap-2.5">
              <Lock className="mt-1 h-4 w-4 shrink-0 text-forest-700" aria-hidden="true" />
              The shared secret is stored encrypted at rest.
            </li>
          </ul>
          <button
            type="button"
            onClick={() => {
              void handleStartSetup()
            }}
            disabled={busy}
            className="ocms-btn-primary w-full py-2.5"
          >
            {busy ? (
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Smartphone className="h-4 w-4" aria-hidden="true" />
            )}
            Begin enrolment
          </button>
        </div>
      )}

      <p className="mt-6 border-t border-cream-200 pt-3 text-[11px] leading-5 text-ink-500">
        Sessions are bound to the network address that signed in and close after
        15 minutes without activity.
      </p>
    </Modal>
  )
}
