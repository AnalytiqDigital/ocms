import { useState, type FormEvent } from 'react'
import { Award, LoaderCircle, Save } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import { GRADE_LABELS, gradesApi } from '@/lib/assessment'
import type {
  AttendanceRecord,
  CourseGrade,
  CourseGradeValue,
} from '@/types/assessment'

interface GradeDialogProps {
  record: AttendanceRecord
  existing: CourseGrade | null
  onClose: () => void
  onSaved: (grade: CourseGrade) => void
}

const GRADE_OPTIONS: CourseGradeValue[] = [
  'distinction',
  'merit',
  'pass',
  'fail',
  'incomplete',
]

export function GradeDialog({
  record,
  existing,
  onClose,
  onSaved,
}: GradeDialogProps) {
  const [grade, setGrade] = useState<CourseGradeValue>(
    existing?.grade ?? 'pass',
  )
  const [score, setScore] = useState(existing?.score ?? '')
  const [remarks, setRemarks] = useState(existing?.remarks ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const parsed = score.trim() === '' ? null : Number(score)
    if (parsed !== null && (Number.isNaN(parsed) || parsed < 0 || parsed > 100)) {
      setError('Enter a score between 0 and 100, or leave the score blank.')
      return
    }
    setSaving(true)
    setError(null)
    try {
      const saved = await gradesApi.upsert(record.assignment_id, {
        grade,
        score: parsed === null ? null : String(parsed),
        remarks,
      })
      onSaved(saved)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The course grade could not be saved. Please try again.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Record course grade"
      description={`${record.officer.rank.abbreviation} ${record.officer.full_name} · ${record.course.code}`}
      eyebrow="Verified assessment"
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
            form="grade-form"
            className="ocms-btn-primary"
            disabled={saving}
          >
            {saving ? (
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Save className="h-4 w-4" aria-hidden="true" />
            )}
            Save grade
          </button>
        </div>
      }
    >
      <form id="grade-form" className="space-y-4" onSubmit={handleSubmit}>
        <div className="flex items-start gap-3 rounded-lg border border-cream-200 bg-cream-50/70 px-3 py-2.5">
          <Award className="mt-0.5 h-4 w-4 shrink-0 text-gold-600" aria-hidden="true" />
          <p className="text-xs leading-5 text-ink-600">
            A verified grade updates the officer&apos;s 360 profile immediately
            and records the verifying officer and timestamp.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="grade-value" className="ocms-label">
              Grade
            </label>
            <select
              id="grade-value"
              value={grade}
              onChange={(event) =>
                setGrade(event.target.value as CourseGradeValue)
              }
              className="ocms-input"
            >
              {GRADE_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {GRADE_LABELS[option]}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="grade-score" className="ocms-label">
              Score <span className="font-normal text-ink-500">(optional)</span>
            </label>
            <input
              id="grade-score"
              type="number"
              min={0}
              max={100}
              step="0.01"
              value={score}
              onChange={(event) => setScore(event.target.value)}
              placeholder="0 – 100"
              className="ocms-input"
            />
          </div>
        </div>

        <div>
          <label htmlFor="grade-remarks" className="ocms-label">
            Remarks <span className="font-normal text-ink-500">(optional)</span>
          </label>
          <textarea
            id="grade-remarks"
            value={remarks}
            onChange={(event) => setRemarks(event.target.value)}
            rows={3}
            maxLength={2000}
            placeholder="Assessment board comment or moderation note."
            className="ocms-input resize-none"
          />
        </div>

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
