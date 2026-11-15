import { useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  LoaderCircle,
  ScanText,
  ShieldAlert,
  XCircle,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError, apiUrl } from '@/lib/api'
import { formatDateTime, formatFileSize, formatServiceDate } from '@/lib/format'
import { gapsApi } from '@/lib/gaps'
import {
  LEGACY_STATUS_LABELS,
  LEGACY_STATUS_TONES,
  legacyApi,
  normalizeReviewNotes,
  validateConfirmation,
  validateRejection,
} from '@/lib/legacy'
import type { LegacyDocumentDetail } from '@/types/legacy'
import type { GapCourseOption } from '@/types/gaps'

interface LegacyDocumentDialogProps {
  documentId: string
  canWrite: boolean
  onClose: () => void
  onChanged: (document: LegacyDocumentDetail) => void
}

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

export function LegacyDocumentDialog({
  documentId,
  canWrite,
  onClose,
  onChanged,
}: LegacyDocumentDialogProps) {
  const [document, setDocument] = useState<LegacyDocumentDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [courses, setCourses] = useState<GapCourseOption[]>([])
  const [coursesError, setCoursesError] = useState<string | null>(null)

  const [courseId, setCourseId] = useState('')
  const [completionDate, setCompletionDate] = useState('')
  const [grade, setGrade] = useState('')
  const [remarks, setRemarks] = useState('')
  const [reviewNotes, setReviewNotes] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState<'confirm' | 'reject' | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setLoadError(null)
    legacyApi
      .get(documentId, controller.signal)
      .then((result) => {
        setDocument(result)
        setCourseId(result.matched_course?.id ?? '')
        setCompletionDate(result.parsed_completion_date ?? '')
        setGrade(result.parsed_grade ?? '')
        setReviewNotes(result.review_notes)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setLoadError(
          errorMessage(requestError, 'The certificate import could not be loaded.'),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [documentId])

  useEffect(() => {
    if (!canWrite) {
      return
    }
    const controller = new AbortController()
    setCoursesError(null)
    gapsApi
      .courses('catalogue', controller.signal)
      .then((response) => setCourses(response.items))
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setCoursesError(
          errorMessage(requestError, 'The course catalogue could not be loaded.'),
        )
      })
    return () => controller.abort()
  }, [canWrite])

  const pending = document?.status === 'pending_review'
  const editable = canWrite && pending

  async function handleConfirm() {
    if (!document || saving) {
      return
    }
    const confirmationError = validateConfirmation(courseId, completionDate)
    if (confirmationError) {
      setFormError(confirmationError)
      return
    }
    setSaving('confirm')
    setFormError(null)
    try {
      const updated = await legacyApi.confirm(document.id, {
        course_id: courseId,
        completion_date: completionDate,
        grade: grade.trim(),
        remarks: normalizeReviewNotes(remarks),
        review_notes: normalizeReviewNotes(reviewNotes),
      })
      onChanged(updated)
    } catch (requestError) {
      setFormError(
        errorMessage(
          requestError,
          'The verified course record could not be saved.',
        ),
      )
    } finally {
      setSaving(null)
    }
  }

  async function handleReject() {
    if (!document || saving) {
      return
    }
    const rejectionError = validateRejection(reviewNotes)
    if (rejectionError) {
      setFormError(rejectionError)
      return
    }
    setSaving('reject')
    setFormError(null)
    try {
      const updated = await legacyApi.reject(document.id, {
        review_notes: normalizeReviewNotes(reviewNotes),
      })
      onChanged(updated)
    } catch (requestError) {
      setFormError(
        errorMessage(requestError, 'The certificate import could not be rejected.'),
      )
    } finally {
      setSaving(null)
    }
  }

  return (
    <Modal
      title="Review scanned certificate"
      eyebrow="Legacy records"
      description="OCR output is a draft only. Compare it with the scan, correct anything that is wrong, then save it to the officer's course history."
      width="xl"
      onClose={onClose}
      footer={
        editable ? (
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[11px] leading-4 text-ink-500">
              Confirming writes a completed course record and refreshes eligibility.
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={handleReject}
                disabled={saving !== null}
                className="ocms-btn-secondary text-red-700"
              >
                {saving === 'reject' ? (
                  <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <XCircle className="h-4 w-4" aria-hidden="true" />
                )}
                Reject
              </button>
              <button
                type="button"
                onClick={handleConfirm}
                disabled={saving !== null}
                className="ocms-btn-primary"
              >
                {saving === 'confirm' ? (
                  <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                )}
                Confirm record
              </button>
            </div>
          </div>
        ) : (
          <div className="flex justify-end">
            <button type="button" onClick={onClose} className="ocms-btn-secondary">
              Close
            </button>
          </div>
        )
      }
    >
      {loading ? (
        <p role="status" className="flex items-center justify-center gap-2 py-10 text-xs text-ink-500">
          <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading the certificate import…
        </p>
      ) : loadError ? (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          {loadError}
        </div>
      ) : document ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2.5">
            <div className="min-w-0">
              <p className="text-xs font-semibold text-forest-900">
                {document.original_filename}
              </p>
              <p className="text-[11px] text-ink-500">
                {formatFileSize(document.size_bytes)} · uploaded {formatDateTime(document.created_at)}
                {document.ocr_confidence !== null
                  ? ` · OCR confidence ${Math.round(document.ocr_confidence * 100)}%`
                  : ` · ${document.ocr_engine}`}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${LEGACY_STATUS_TONES[document.status]}`}
              >
                {LEGACY_STATUS_LABELS[document.status]}
              </span>
              <a
                href={apiUrl(`/legacy-documents/${document.id}/file`)}
                target="_blank"
                rel="noreferrer"
                className="ocms-btn-secondary px-2.5 py-1 text-[11px]"
              >
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                Open scan
              </a>
            </div>
          </div>

          {document.draft_warnings.length > 0 ? (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5">
              <p className="flex items-center gap-1.5 text-[11px] font-semibold text-amber-900">
                <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                Parser caveats
              </p>
              <ul className="mt-1 list-disc space-y-0.5 pl-5 text-[11px] leading-4 text-amber-900">
                {document.draft_warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </div>
          ) : null}

          <section aria-labelledby="ocr-findings" className="rounded-lg border border-cream-200 p-3">
            <h3 id="ocr-findings" className="flex items-center gap-1.5 text-xs font-semibold text-forest-900">
              <ScanText className="h-3.5 w-3.5 text-forest-700" aria-hidden="true" />
              What the OCR extracted
            </h3>
            <dl className="mt-2 grid gap-2 text-[11px] leading-4 sm:grid-cols-2">
              <div>
                <dt className="text-ink-500">Course on the certificate</dt>
                <dd className="font-medium text-forest-900">
                  {document.parsed_course_code ? `${document.parsed_course_code} · ` : ''}
                  {document.parsed_course_title ?? 'Not detected'}
                </dd>
              </div>
              <div>
                <dt className="text-ink-500">Catalogue match</dt>
                <dd className="font-medium text-forest-900">
                  {document.matched_course
                    ? `${document.matched_course.code} — ${document.matched_course.title}`
                    : 'No confident match'}
                  {document.match_confidence !== null
                    ? ` (${Math.round(document.match_confidence * 100)}%)`
                    : ''}
                </dd>
              </div>
              <div>
                <dt className="text-ink-500">Completion date</dt>
                <dd className="font-medium text-forest-900">
                  {formatServiceDate(document.parsed_completion_date, 'Not detected')}
                </dd>
              </div>
              <div>
                <dt className="text-ink-500">Grade</dt>
                <dd className="font-medium text-forest-900">
                  {document.parsed_grade ?? 'Not detected'}
                </dd>
              </div>
            </dl>
            {document.raw_text ? (
              <details className="mt-2">
                <summary className="cursor-pointer text-[11px] font-medium text-forest-800">
                  Extracted text
                </summary>
                <pre className="mt-1.5 max-h-40 overflow-auto whitespace-pre-wrap rounded-md bg-cream-50 p-2 font-mono text-[10px] leading-4 text-ink-600">
                  {document.raw_text}
                </pre>
              </details>
            ) : null}
          </section>

          {editable ? (
            <section aria-labelledby="confirm-fields" className="space-y-2">
              <h3 id="confirm-fields" className="text-xs font-semibold text-forest-900">
                Verified record details
              </h3>
              <div className="grid gap-2 sm:grid-cols-2">
                <div>
                  <label htmlFor="legacy-course" className="ocms-label">
                    Course
                  </label>
                  <select
                    id="legacy-course"
                    value={courseId}
                    onChange={(event) => {
                      setCourseId(event.target.value)
                      setFormError(null)
                    }}
                    className="ocms-input"
                  >
                    <option value="">Select the matching course</option>
                    {courses.map((course) => (
                      <option key={course.id} value={course.id}>
                        {course.code} — {course.title}
                      </option>
                    ))}
                  </select>
                  {coursesError ? (
                    <p role="alert" className="mt-1 text-[11px] text-red-700">
                      {coursesError}
                    </p>
                  ) : null}
                </div>
                <div>
                  <label htmlFor="legacy-date" className="ocms-label">
                    Completion date
                  </label>
                  <input
                    id="legacy-date"
                    type="date"
                    value={completionDate}
                    onChange={(event) => {
                      setCompletionDate(event.target.value)
                      setFormError(null)
                    }}
                    className="ocms-input"
                  />
                </div>
                <div>
                  <label htmlFor="legacy-grade" className="ocms-label">
                    Grade (optional)
                  </label>
                  <input
                    id="legacy-grade"
                    value={grade}
                    maxLength={40}
                    onChange={(event) => setGrade(event.target.value)}
                    placeholder="e.g. Distinction"
                    className="ocms-input"
                  />
                </div>
                <div>
                  <label htmlFor="legacy-remarks" className="ocms-label">
                    Record remarks (optional)
                  </label>
                  <input
                    id="legacy-remarks"
                    value={remarks}
                    maxLength={1000}
                    onChange={(event) => setRemarks(event.target.value)}
                    placeholder="e.g. Verified against original certificate"
                    className="ocms-input"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="legacy-notes" className="ocms-label">
                  Review notes
                </label>
                <textarea
                  id="legacy-notes"
                  value={reviewNotes}
                  maxLength={2000}
                  rows={2}
                  onChange={(event) => {
                    setReviewNotes(event.target.value)
                    setFormError(null)
                  }}
                  placeholder="Reason for the decision. Required when rejecting."
                  className="ocms-input resize-y"
                />
              </div>
            </section>
          ) : (
            <section className="rounded-lg border border-cream-200 px-3 py-2.5 text-[11px] leading-4 text-ink-600">
              <p className="font-semibold text-forest-900">Review complete</p>
              <p className="mt-0.5">
                {LEGACY_STATUS_LABELS[document.status]} by{' '}
                {formatDateTime(document.reviewed_at)}
                {document.review_notes ? ` · ${document.review_notes}` : ''}
              </p>
              {document.confirmed_record_id ? (
                <p className="mt-0.5">Saved to the officer's course history.</p>
              ) : null}
            </section>
          )}

          {formError ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-[11px] leading-4 text-red-800"
            >
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {formError}
            </div>
          ) : null}
        </div>
      ) : null}
    </Modal>
  )
}
