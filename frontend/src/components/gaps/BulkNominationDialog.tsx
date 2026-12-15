import { useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  BadgeCheck,
  CheckCircle2,
  LoaderCircle,
  UserRoundCheck,
  XCircle,
} from 'lucide-react'

import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import { formatServiceDate } from '@/lib/format'
import {
  MAX_BULK_JUSTIFICATION,
  MAX_BULK_OFFICERS,
  MIN_BULK_JUSTIFICATION,
  gapsApi,
  normalizeJustification,
  prepareBulkSelection,
  validateBulkJustification,
} from '@/lib/gaps'
import type {
  BulkNominationResponse,
  CareerGapRow,
  GapCourseOption,
} from '@/types/gaps'
import type { CourseEligibilityEvaluation } from '@/types/eligibility'

interface BulkNominationDialogProps {
  rows?: CareerGapRow[]
  eligibleOfficers?: CourseEligibilityEvaluation[]
  initialCourseId?: string
  submitImmediately?: boolean
  onClose: () => void
  onCompleted: () => void
}

const EMPTY_GAP_ROWS: CareerGapRow[] = []

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError
    ? error.message
    : error instanceof Error
      ? error.message
      : fallback
}

/** Picks the missed course most of the selected officers share. */
function preferredCourseId(rows: CareerGapRow[]): string {
  const counts = new Map<string, number>()
  for (const row of rows) {
    counts.set(row.course.id, (counts.get(row.course.id) ?? 0) + 1)
  }
  let best: string | null = null
  let bestCount = 0
  for (const [courseId, count] of counts) {
    if (count > bestCount) {
      best = courseId
      bestCount = count
    }
  }
  return best ?? ''
}

export function BulkNominationDialog({
  rows,
  eligibleOfficers,
  initialCourseId,
  submitImmediately = false,
  onClose,
  onCompleted,
}: BulkNominationDialogProps) {
  const gapRows = rows ?? EMPTY_GAP_ROWS
  const selection = useMemo(
    () =>
      prepareBulkSelection(
        eligibleOfficers
          ? eligibleOfficers.map((evaluation) => evaluation.officer.id)
          : gapRows.map((row) => row.officer.id),
      ),
    [eligibleOfficers, gapRows],
  )

  const [courses, setCourses] = useState<GapCourseOption[]>([])
  const [coursesLoading, setCoursesLoading] = useState(true)
  const [coursesError, setCoursesError] = useState<string | null>(null)
  const [courseId, setCourseId] = useState('')
  const [justification, setJustification] = useState('')
  const [submit, setSubmit] = useState(submitImmediately)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [result, setResult] = useState<BulkNominationResponse | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    setCoursesLoading(true)
    setCoursesError(null)
    gapsApi
      .courses('nomination', controller.signal)
      .then((response) => {
        const open = response.items.filter((course) => course.nomination_open)
        setCourses(open)
        const preferred = initialCourseId || preferredCourseId(gapRows)
        setCourseId(open.some((course) => course.id === preferred) ? preferred : '')
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setCoursesError(
          errorMessage(
            requestError,
            'The nomination course list could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setCoursesLoading(false)
        }
      })
    return () => controller.abort()
  }, [gapRows, initialCourseId])

  const cleanedJustification = normalizeJustification(justification)
  const selectedCourse = courses.find((course) => course.id === courseId) ?? null
  const selectionError = selection.error

  async function handleSubmit() {
    if (saving || selectionError) {
      return
    }
    if (!courseId) {
      setFormError('Select the course receiving these nominations.')
      return
    }
    const justificationError = validateBulkJustification(cleanedJustification)
    if (justificationError) {
      setFormError(justificationError)
      return
    }
    setSaving(true)
    setFormError(null)
    try {
      const response = await gapsApi.nominate({
        course_id: courseId,
        officer_ids: selection.officerIds,
        justification: cleanedJustification,
        submit,
      })
      setResult(response)
      setJustification('')
    } catch (requestError) {
      setFormError(
        errorMessage(
          requestError,
          'The selected officers could not be added to the nomination pool.',
        ),
      )
    } finally {
      setSaving(false)
    }
  }

  if (result) {
    return (
      <Modal
        title={
          result.failed === 0
            ? 'Officers added to the nomination pool'
            : 'Bulk nomination completed with exceptions'
        }
        eyebrow="Bulk nomination"
        description={`${result.course.code} — ${result.course.title}`}
        width="lg"
        onClose={onCompleted}
        footer={
          <div className="flex justify-end">
            <button type="button" onClick={onCompleted} className="ocms-btn-primary">
              Done
            </button>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="grid gap-2 sm:grid-cols-3">
            {[
              { label: 'Requested', value: result.requested },
              { label: 'Nominated', value: result.nominated },
              { label: 'Rejected', value: result.failed },
            ].map((stat) => (
              <div
                key={stat.label}
                className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2"
              >
                <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                  {stat.label}
                </p>
                <p className="mt-0.5 font-display text-xl font-semibold text-forest-900">
                  {stat.value}
                </p>
              </div>
            ))}
          </div>
          <p className="text-[11px] leading-4 text-ink-500">
            {result.submitted
              ? 'Each accepted nomination was submitted for review.'
              : 'Each accepted nomination was saved as a draft for completion.'}
          </p>
          <ul className="divide-y divide-cream-200 rounded-lg border border-cream-200">
            {result.results.map((item) => (
              <li
                key={item.officer_id}
                className="flex items-start gap-2.5 px-3 py-2.5"
              >
                {item.nominated ? (
                  <CheckCircle2
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                    aria-hidden="true"
                  />
                ) : (
                  <XCircle
                    className="mt-0.5 h-4 w-4 shrink-0 text-red-600"
                    aria-hidden="true"
                  />
                )}
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-semibold text-forest-900">
                    {item.full_name || 'Officer'}
                    {item.service_number ? ` · ${item.service_number}` : ''}
                  </p>
                  <p className="text-[11px] leading-4 text-ink-500">
                    {item.nominated
                      ? 'Added to the nomination pool.'
                      : item.reason ?? 'The nomination was rejected.'}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </Modal>
    )
  }

  return (
    <Modal
      title={
        eligibleOfficers
          ? 'Bulk nominate eligible officers'
          : 'Add overdue officers to a nomination pool'
      }
      eyebrow="Bulk nomination"
      description="Each selected officer is re-screened by the server; rejected officers are reported without stopping the batch."
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] leading-4 text-ink-500">
            {submit
              ? 'Accepted nominations are submitted for review immediately.'
              : 'Accepted nominations are saved as drafts.'}
          </p>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="ocms-btn-secondary" disabled={saving}>
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSubmit}
              disabled={saving || Boolean(selectionError) || !courseId}
              className="ocms-btn-primary"
            >
              {saving ? (
                <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <UserRoundCheck className="h-4 w-4" aria-hidden="true" />
              )}
              Nominate {selection.officerIds.length}
            </button>
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        {selectionError ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-[11px] leading-4 text-amber-900"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {selectionError}
          </div>
        ) : null}

        <div>
          <p className="ocms-label">Selected officers ({selection.officerIds.length})</p>
          <ul className="mt-1 max-h-40 space-y-1 overflow-y-auto rounded-lg border border-cream-200 bg-cream-50/40 p-2">
            {eligibleOfficers
              ? eligibleOfficers.map((evaluation) => (
                  <li
                    key={evaluation.officer.id}
                    className="flex items-center justify-between gap-2 rounded-md bg-white px-2.5 py-1.5"
                  >
                    <span className="min-w-0 text-[11px] leading-4">
                      <span className="font-semibold text-forest-900">
                        {evaluation.officer.rank.abbreviation}{' '}
                        {evaluation.officer.full_name}
                      </span>
                      <span className="block text-ink-500">
                        {evaluation.officer.service_number}
                      </span>
                    </span>
                    <EligibilityCategoryBadge category={evaluation.category} />
                  </li>
                ))
              : gapRows.map((row) => (
                  <li
                    key={`${row.officer.id}-${row.course.id}`}
                    className="flex items-center justify-between gap-2 rounded-md bg-white px-2.5 py-1.5"
                  >
                    <span className="min-w-0 text-[11px] leading-4">
                      <span className="font-semibold text-forest-900">
                        {row.officer.rank.abbreviation} {row.officer.full_name}
                      </span>
                      <span className="block text-ink-500">
                        {row.officer.service_number} · missed {row.course.code}
                      </span>
                    </span>
                    <span className="shrink-0 rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-semibold text-red-700 ring-1 ring-red-200">
                      {row.months_overdue} mo overdue
                    </span>
                  </li>
                ))}
          </ul>
          <p className="mt-1 text-[11px] text-ink-500">
            Up to {MAX_BULK_OFFICERS} officers per batch.
          </p>
        </div>

        <div>
          <label htmlFor="bulk-course" className="ocms-label">
            Receiving course
          </label>
          <select
            id="bulk-course"
            value={courseId}
            onChange={(event) => {
              setCourseId(event.target.value)
              setFormError(null)
            }}
            disabled={coursesLoading || courses.length === 0}
            className="ocms-input"
          >
            <option value="">
              {coursesLoading
                ? 'Loading open courses…'
                : courses.length === 0
                  ? 'No courses are open for nomination'
                  : 'Select a course'}
            </option>
            {courses.map((course) => (
              <option key={course.id} value={course.id}>
                {course.code} — {course.title}
                {course.start_date ? ` · starts ${formatServiceDate(course.start_date)}` : ''}
              </option>
            ))}
          </select>
          {selectedCourse ? (
            <p className="mt-1.5 text-[11px] text-ink-500">
              {selectedCourse.slots !== null
                ? `${selectedCourse.slots} slot${selectedCourse.slots === 1 ? '' : 's'} · `
                : ''}
              nominations close{' '}
              {formatServiceDate(selectedCourse.nomination_close_date ?? null, 'when the course starts')}
              .
            </p>
          ) : null}
          {coursesError ? (
            <p role="alert" className="mt-1.5 flex items-center gap-1 text-[11px] text-red-700">
              <AlertCircle className="h-3 w-3" aria-hidden="true" />
              {coursesError}
            </p>
          ) : null}
        </div>

        <div>
          <label htmlFor="bulk-justification" className="ocms-label">
            Justification
          </label>
          <textarea
            id="bulk-justification"
            value={justification}
            onChange={(event) => {
              setJustification(event.target.value)
              setFormError(null)
            }}
            rows={3}
            maxLength={MAX_BULK_JUSTIFICATION}
            placeholder="Career progression requirement identified by the gap analysis."
            className="ocms-input resize-y"
          />
          <p className="mt-1 flex items-center justify-between text-[11px] text-ink-500">
            <span>Minimum {MIN_BULK_JUSTIFICATION} characters.</span>
            <span>{cleanedJustification.length}/{MAX_BULK_JUSTIFICATION}</span>
          </p>
        </div>

        <label className="flex items-start gap-2 rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2.5">
          <input
            type="checkbox"
            checked={submit}
            onChange={(event) => setSubmit(event.target.checked)}
            className="mt-0.5 h-3.5 w-3.5 accent-forest-800"
          />
          <span>
            <span className="block text-xs font-semibold text-forest-900">
              Submit for review immediately
            </span>
            <span className="block text-[11px] leading-4 text-ink-500">
              Uncheck to keep the nominations as drafts the nominating officer can complete.
            </span>
          </span>
        </label>

        {formError ? (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-[11px] leading-4 text-red-800"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {formError}
          </div>
        ) : (
          <p className="flex items-start gap-1.5 text-[11px] leading-4 text-ink-500">
            <BadgeCheck
              className="mt-0.5 h-3.5 w-3.5 shrink-0 text-forest-700"
              aria-hidden="true"
            />
            Every officer still passes mandatory eligibility, capacity, and duplicate checks before a nomination is saved.
          </p>
        )}
      </div>
    </Modal>
  )
}
