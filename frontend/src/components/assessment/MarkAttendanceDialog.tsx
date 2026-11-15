import { useState, type FormEvent } from 'react'
import { LoaderCircle, Save } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import {
  ATTENDANCE_STATUS_LABELS,
  COMPLETION_STATUS_LABELS,
  attendanceApi,
} from '@/lib/assessment'
import type {
  AttendanceRecord,
  AttendanceStatus,
  CompletionStatus,
} from '@/types/assessment'

interface MarkAttendanceDialogProps {
  record: AttendanceRecord
  onClose: () => void
  onSaved: (record: AttendanceRecord) => void
}

const ATTENDANCE_OPTIONS: AttendanceStatus[] = [
  'pending',
  'present',
  'absent',
  'excused',
]

const COMPLETION_OPTIONS: CompletionStatus[] = [
  'in_progress',
  'completed',
  'incomplete',
  'withdrawn',
]

export function MarkAttendanceDialog({
  record,
  onClose,
  onSaved,
}: MarkAttendanceDialogProps) {
  const [attendanceStatus, setAttendanceStatus] = useState<AttendanceStatus>(
    record.attendance_status,
  )
  const [completionStatus, setCompletionStatus] = useState<CompletionStatus>(
    record.completion_status,
  )
  const [remarks, setRemarks] = useState(record.remarks)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const completionChanged = completionStatus !== record.completion_status
  const revoking =
    record.completion_status === 'completed' &&
    completionChanged &&
    record.feedback?.status === 'pending'

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const updated = await attendanceApi.update(record.id, {
        attendance_status: attendanceStatus,
        completion_status: completionStatus,
        remarks,
      })
      onSaved(updated)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The attendance record could not be saved. Please try again.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Mark attendance"
      description={`${record.officer.rank.abbreviation} ${record.officer.full_name} · ${record.course.code}`}
      eyebrow="Attendance register"
      width="md"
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
            type="submit"
            form="mark-attendance-form"
            className="ocms-btn-primary"
            disabled={saving}
          >
            {saving ? (
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Save className="h-4 w-4" aria-hidden="true" />
            )}
            Save record
          </button>
        </div>
      }
    >
      <form
        id="mark-attendance-form"
        className="space-y-4"
        onSubmit={handleSubmit}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="attendance-status" className="ocms-label">
              Attendance
            </label>
            <select
              id="attendance-status"
              value={attendanceStatus}
              onChange={(event) =>
                setAttendanceStatus(event.target.value as AttendanceStatus)
              }
              className="ocms-input"
            >
              {ATTENDANCE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {ATTENDANCE_STATUS_LABELS[option]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="completion-status" className="ocms-label">
              Completion
            </label>
            <select
              id="completion-status"
              value={completionStatus}
              onChange={(event) =>
                setCompletionStatus(event.target.value as CompletionStatus)
              }
              className="ocms-input"
            >
              {COMPLETION_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {COMPLETION_STATUS_LABELS[option]}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label htmlFor="attendance-remarks" className="ocms-label">
            Remarks <span className="font-normal text-ink-500">(optional)</span>
          </label>
          <textarea
            id="attendance-remarks"
            value={remarks}
            onChange={(event) => setRemarks(event.target.value)}
            rows={3}
            maxLength={2000}
            placeholder="Syndicate, absence authority, or completion notes."
            className="ocms-input resize-none"
          />
        </div>

        {completionChanged && completionStatus === 'completed' ? (
          <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs leading-5 text-emerald-800">
            Completing this assignment issues a secure, single-use feedback link
            to the officer. The link expires automatically and can be reissued
            from the register.
          </p>
        ) : null}

        {revoking ? (
          <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-800">
            Changing the completion status revokes the officer&apos;s pending
            feedback link. Submitted feedback cannot be reversed.
          </p>
        ) : null}

        {record.feedback?.status === 'submitted' ? (
          <p className="rounded-lg border border-cream-300 bg-cream-50 px-3 py-2 text-xs leading-5 text-ink-600">
            Feedback has been submitted for this assignment. The completion
            record can no longer be reversed.
          </p>
        ) : null}

        {error ? (
          <p
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
          >
            {error}
          </p>
        ) : null}
      </form>
    </Modal>
  )
}
