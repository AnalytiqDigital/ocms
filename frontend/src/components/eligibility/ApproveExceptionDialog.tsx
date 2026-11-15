import { useState, type FormEvent } from 'react'
import { AlertCircle, LoaderCircle, ShieldCheck } from 'lucide-react'

import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import {
  EXCEPTION_REASON_MAX_LENGTH,
  eligibilityApi,
  normalizeExceptionReason,
  validateExceptionReason,
} from '@/lib/eligibility'
import type { CourseEligibilityEvaluation } from '@/types/eligibility'

interface ApproveExceptionDialogProps {
  courseId: string
  evaluation: CourseEligibilityEvaluation
  onClose: () => void
  onApproved: (evaluation: CourseEligibilityEvaluation) => void
}

export function ApproveExceptionDialog({
  courseId,
  evaluation,
  onClose,
  onApproved,
}: ApproveExceptionDialogProps) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) {
      return
    }
    setError(null)

    const validationError = validateExceptionReason(reason)
    if (validationError) {
      setError(validationError)
      return
    }

    setSubmitting(true)
    try {
      const updated = await eligibilityApi.approveException(courseId, {
        officer_id: evaluation.officer.id,
        reason: normalizeExceptionReason(reason),
      })
      onApproved(updated)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The exception could not be approved. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      title="Approve eligibility exception"
      eyebrow="Command waiver"
      description={`${evaluation.officer.full_name} · ${evaluation.officer.service_number}`}
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-ink-500">
            The audit reason is stored permanently against this course and
            officer.
          </p>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="ocms-btn-secondary"
            >
              Cancel
            </button>
            <button
              type="submit"
              form="approve-exception-form"
              disabled={submitting}
              className="ocms-btn-primary"
            >
              {submitting ? (
                <LoaderCircle
                  className="h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
              ) : (
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              )}
              Approve exception
            </button>
          </div>
        </div>
      }
    >
      <form
        id="approve-exception-form"
        onSubmit={handleSubmit}
        className="space-y-4"
      >
        <div className="flex flex-wrap items-center gap-2">
          <EligibilityCategoryBadge category={evaluation.category} />
          <span className="text-[11px] text-ink-500">
            {evaluation.officer.rank.title} · {evaluation.officer.corps.name}
          </span>
        </div>

        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3">
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-amber-800">
            Engine assessment
          </p>
          <p className="mt-1 text-xs leading-5 text-amber-900">
            {evaluation.decision_reason}
          </p>
        </div>

        <div>
          <label
            htmlFor="exception-reason"
            className="mb-1.5 block text-[13px] font-medium text-ink-700"
          >
            Audit reason (required)
          </label>
          <textarea
            id="exception-reason"
            name="reason"
            rows={5}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={EXCEPTION_REASON_MAX_LENGTH}
            required
            aria-required="true"
            aria-invalid={error !== null}
            aria-describedby="exception-reason-help"
            placeholder="Record the command authority and justification for waiving the failed or unverified criterion."
            className="ocms-input resize-y"
          />
          <div
            id="exception-reason-help"
            className="mt-1 flex items-center justify-between gap-2 text-[11px] text-ink-500"
          >
            <span>Minimum 10 characters. This reason cannot be edited later.</span>
            <span>
              {reason.length}/{EXCEPTION_REASON_MAX_LENGTH}
            </span>
          </div>
        </div>

        {error ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs leading-5 text-red-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <p>{error}</p>
          </div>
        ) : null}
      </form>
    </Modal>
  )
}
