import { useState } from 'react'
import {
  AlertCircle,
  LoaderCircle,
  ShieldAlert,
  UserMinus,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import {
  OVERRIDE_JUSTIFICATION_MIN_LENGTH,
  nominationsApi,
  normalizeComment,
  validateOverrideJustification,
} from '@/lib/nominations'
import type { CourseBrief } from '@/types/courses'
import type { NominationDetail } from '@/types/workflow'

interface OverrideRemoveDialogProps {
  course: CourseBrief
  officerId: string
  officerName: string
  onClose: () => void
  onRemoved: (detail: NominationDetail) => void
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message
  }
  return error instanceof Error ? error.message : fallback
}

export function OverrideRemoveDialog({
  course,
  officerId,
  officerName,
  onClose,
  onRemoved,
}: OverrideRemoveDialogProps) {
  const [justification, setJustification] = useState('')
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const cleaned = normalizeComment(justification)
  const justificationError =
    cleaned.length > 0 && cleaned.length < OVERRIDE_JUSTIFICATION_MIN_LENGTH
      ? `Use at least ${OVERRIDE_JUSTIFICATION_MIN_LENGTH} characters.`
      : null

  async function handleSubmit() {
    if (saving) {
      return
    }
    const validation = validateOverrideJustification(justification)
    if (validation) {
      setFormError(validation)
      return
    }
    setSaving(true)
    setFormError(null)
    try {
      const detail = await nominationsApi.removeOverride({
        course_id: course.id,
        officer_id: officerId,
        justification: cleaned,
      })
      onRemoved(detail)
    } catch (requestError) {
      setFormError(
        errorMessage(
          requestError,
          'The officer could not be removed by override.',
        ),
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Remove officer by override"
      eyebrow="Command override"
      description={`${course.code} — ${course.title}`}
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="ocms-btn-secondary"
            disabled={saving}
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSubmit}
            disabled={saving || cleaned.length < OVERRIDE_JUSTIFICATION_MIN_LENGTH}
            className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? (
              <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <UserMinus className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            Remove officer
          </button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex items-start gap-2.5 rounded-lg border border-gold-300 bg-gold-200/25 px-3.5 py-3 text-xs leading-5 text-ink-700">
          <ShieldAlert
            className="mt-0.5 h-4 w-4 shrink-0 text-gold-600"
            aria-hidden="true"
          />
          <p>
            <strong className="font-semibold text-forest-900">
              {officerName}
            </strong>{' '}
            will be withdrawn from this course and any roster entry will be
            cancelled. The override, your account, and the justification are
            recorded in the nomination audit trail. Overrides close once the
            course starts.
          </p>
        </div>

        <div>
          <label htmlFor="override-remove-justification" className="ocms-label">
            Justification
          </label>
          <textarea
            id="override-remove-justification"
            value={justification}
            onChange={(event) => {
              setJustification(event.target.value)
              setFormError(null)
            }}
            rows={3}
            maxLength={2000}
            placeholder="State the command authority direction for removing this officer."
            className="ocms-input resize-y"
          />
          <p className="mt-1 flex items-center justify-between text-[11px] text-ink-500">
            <span>Minimum {OVERRIDE_JUSTIFICATION_MIN_LENGTH} characters.</span>
            <span>{cleaned.length}/2000</span>
          </p>
          {justificationError ? (
            <p className="mt-1 text-[11px] text-amber-700">
              {justificationError}
            </p>
          ) : null}
        </div>

        {formError ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-[11px] leading-4 text-red-800"
          >
            <AlertCircle
              className="mt-0.5 h-3.5 w-3.5 shrink-0"
              aria-hidden="true"
            />
            {formError}
          </div>
        ) : null}
      </div>
    </Modal>
  )
}
