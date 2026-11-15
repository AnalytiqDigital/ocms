import { useState } from 'react'
import { AlertCircle, LoaderCircle, UserMinus } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import { assignmentApi } from '@/lib/assignments'
import { normalizeComment } from '@/lib/nominations'
import type { CourseBrief } from '@/types/courses'
import type { Assignment } from '@/types/workflow'

const MIN_JUSTIFICATION = 10

interface CancelAssignmentDialogProps {
  assignmentId: string
  course: CourseBrief
  officerName: string
  onClose: () => void
  onCancelled: (assignment: Assignment) => void
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message
  }
  return error instanceof Error ? error.message : fallback
}

export function CancelAssignmentDialog({
  assignmentId,
  course,
  officerName,
  onClose,
  onCancelled,
}: CancelAssignmentDialogProps) {
  const [justification, setJustification] = useState('')
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const cleaned = normalizeComment(justification)
  const justificationError =
    cleaned.length > 0 && cleaned.length < MIN_JUSTIFICATION
      ? `Use at least ${MIN_JUSTIFICATION} characters.`
      : null

  async function handleSubmit() {
    if (saving) {
      return
    }
    if (cleaned.length < MIN_JUSTIFICATION) {
      setFormError(
        `Provide a cancellation justification of at least ${MIN_JUSTIFICATION} characters.`,
      )
      return
    }
    setSaving(true)
    setFormError(null)
    try {
      const assignment = await assignmentApi.cancel(assignmentId, cleaned)
      onCancelled(assignment)
    } catch (requestError) {
      setFormError(
        errorMessage(
          requestError,
          'The roster entry could not be cancelled.',
        ),
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Cancel roster entry"
      eyebrow="Course assignment"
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
            Keep on roster
          </button>
          <button
            type="button"
            onClick={handleSubmit}
            disabled={saving || cleaned.length < MIN_JUSTIFICATION}
            className="inline-flex items-center gap-2 rounded-lg bg-red-600 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? (
              <LoaderCircle
                className="h-3.5 w-3.5 animate-spin"
                aria-hidden="true"
              />
            ) : (
              <UserMinus className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            Cancel entry
          </button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-xs leading-5 text-red-800">
          <AlertCircle
            className="mt-0.5 h-4 w-4 shrink-0"
            aria-hidden="true"
          />
          <p>
            <strong className="font-semibold text-forest-900">
              {officerName}
            </strong>{' '}
            will be taken off this course roster. The slot is freed for another
            nomination, and the cancellation and your justification are written
            to the audit trail. Rosters close once the course starts, and a
            completed assignment cannot be cancelled.
          </p>
        </div>

        <div>
          <label htmlFor="cancel-assignment-justification" className="ocms-label">
            Justification
          </label>
          <textarea
            id="cancel-assignment-justification"
            value={justification}
            onChange={(event) => {
              setJustification(event.target.value)
              setFormError(null)
            }}
            rows={3}
            maxLength={2000}
            placeholder="State why the officer is leaving the roster before delivery."
            className="ocms-input resize-y"
          />
          <p className="mt-1 flex items-center justify-between text-[11px] text-ink-500">
            <span>Minimum {MIN_JUSTIFICATION} characters.</span>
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
