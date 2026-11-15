import { useId, useState, type FormEvent } from 'react'
import { KeyRound, LoaderCircle } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import { MIN_PASSWORD_LENGTH, passwordProblems, usersApi } from '@/lib/users'
import type { ManagedUser } from '@/types/users'

interface ResetPasswordDialogProps {
  user: ManagedUser
  onClose: () => void
  onReset: (user: ManagedUser) => void
}

export function ResetPasswordDialog({
  user,
  onClose,
  onReset,
}: ResetPasswordDialogProps) {
  const formId = useId()
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)

    const problems = passwordProblems(password)
    if (problems.length > 0) {
      setError(`Password is too weak. ${problems.join(' ')}`)
      return
    }
    if (password !== confirmPassword) {
      setError('The password confirmation does not match.')
      return
    }

    setSubmitting(true)
    try {
      onReset(await usersApi.resetPassword(user.id, password))
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The password could not be reset. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      title="Reset password"
      eyebrow="System administration"
      description={`Issue a new password for ${user.full_name} (${user.email}). The existing password stops working immediately.`}
      width="md"
      onClose={onClose}
      footer={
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
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <KeyRound className="h-4 w-4" aria-hidden="true" />
            )}
            Reset password
          </button>
        </div>
      }
    >
      <form id={formId} onSubmit={handleSubmit} className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
          >
            {error}
          </div>
        ) : null}

        <div>
          <label htmlFor="reset-password" className="ocms-label">
            New password
            <span className="ml-0.5 text-red-600" aria-hidden="true">
              *
            </span>
          </label>
          <input
            id="reset-password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="ocms-input"
            autoComplete="new-password"
            required
          />
          <p className="mt-1 text-[11px] text-ink-500">
            At least {MIN_PASSWORD_LENGTH} characters, including a letter and a
            number.
          </p>
        </div>
        <div>
          <label htmlFor="reset-password-confirm" className="ocms-label">
            Confirm new password
            <span className="ml-0.5 text-red-600" aria-hidden="true">
              *
            </span>
          </label>
          <input
            id="reset-password-confirm"
            type="password"
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
            className="ocms-input"
            autoComplete="new-password"
            required
          />
        </div>
        <p className="rounded-lg border border-gold-200 bg-gold-200/20 px-4 py-3 text-[11px] leading-5 text-ink-600">
          Share the new password with the account holder through a secure
          channel. It is not stored in readable form and cannot be viewed later.
        </p>
      </form>
    </Modal>
  )
}
