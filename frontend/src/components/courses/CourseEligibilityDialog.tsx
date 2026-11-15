import { useEffect, useState } from 'react'
import { AlertCircle, ClipboardCheck, LoaderCircle, Save } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { CourseEligibilityFields } from '@/components/courses/CourseEligibilityFields'
import { CourseStatusBadge } from '@/components/courses/CourseStatusBadge'
import { ApiError } from '@/lib/api'
import { courseApi } from '@/lib/courses'
import {
  eligibilityDraftError,
  eligibilityDraftFromCourse,
  eligibilityInputFromDraft,
  emptyEligibilityDraft,
  type EligibilityDraft,
} from '@/lib/courseEligibility'
import type { CourseDetail, CourseReference } from '@/types/courses'

interface CourseEligibilityDialogProps {
  courseId: string
  courseTitle?: string
  reference: CourseReference | null
  onClose: () => void
  onSaved: (course: CourseDetail) => void
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export function CourseEligibilityDialog({
  courseId,
  courseTitle,
  reference: providedReference,
  onClose,
  onSaved,
}: CourseEligibilityDialogProps) {
  const [course, setCourse] = useState<CourseDetail | null>(null)
  const [eligibility, setEligibility] = useState<EligibilityDraft>(
    emptyEligibilityDraft,
  )
  const [reference, setReference] = useState<CourseReference | null>(
    providedReference,
  )
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [referenceAttempt, setReferenceAttempt] = useState(0)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (reference) {
      return
    }
    const controller = new AbortController()
    setReferenceError(null)
    courseApi
      .reference(controller.signal)
      .then((result) => {
        setReference(result)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          requestError instanceof Error
            ? requestError.message
            : 'Course reference data could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [reference, referenceAttempt])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setLoadError(null)
    courseApi
      .get(courseId, controller.signal)
      .then((result) => {
        setCourse(result)
        setEligibility(eligibilityDraftFromCourse(result))
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setLoadError(
          requestError instanceof Error
            ? requestError.message
            : 'The course eligibility configuration could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [courseId, loadAttempt])

  async function handleSave() {
    if (!course) {
      return
    }
    setError(null)
    const validationError = eligibilityDraftError(eligibility)
    if (validationError) {
      setError(validationError)
      return
    }

    setSaving(true)
    try {
      const saved = await courseApi.replaceEligibility(
        course.id,
        eligibilityInputFromDraft(eligibility),
      )
      onSaved(saved)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The eligibility configuration could not be saved.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Course eligibility configuration"
      eyebrow="Eligibility control"
      description={
        course
          ? `${course.code} · ${course.title}`
          : courseTitle
            ? `${courseTitle} — ranks and corps are mandatory; prerequisites are optional.`
            : 'Ranks and corps are the mandatory qualifying criteria.'
      }
      width="xl"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-ink-500">
            Rank and corps must remain set. Changes are recorded against the
            course immediately; written requirements are verified at review.
          </p>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="ocms-btn-secondary">
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSave}
              disabled={
                loading || saving || course === null || reference === null
              }
              className="ocms-btn-primary"
            >
              {saving ? (
                <LoaderCircle
                  className="h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
              ) : (
                <Save className="h-4 w-4" aria-hidden="true" />
              )}
              Save eligibility
            </button>
          </div>
        </div>
      }
    >
      {loading ? (
        <p className="py-10 text-center text-sm text-ink-500">
          Loading the course eligibility configuration…
        </p>
      ) : loadError ? (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
        >
          <p>{loadError}</p>
          <button
            type="button"
            onClick={() => setLoadAttempt((attempt) => attempt + 1)}
            className="mt-2 font-semibold underline underline-offset-2"
          >
            Retry
          </button>
        </div>
      ) : course ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <CourseStatusBadge status={course.status} />
            <span className="inline-flex items-center gap-1 text-[11px] text-ink-500">
              <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
              {course.category.code} · {course.category.name}
            </span>
            {course.status === 'archived' ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-amber-700 ring-1 ring-amber-200">
                <AlertCircle className="h-3 w-3" aria-hidden="true" />
                Archived course
              </span>
            ) : null}
          </div>

          {reference === null ? (
            referenceError ? (
              <div
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
              >
                <p>{referenceError}</p>
                <button
                  type="button"
                  onClick={() => setReferenceAttempt((attempt) => attempt + 1)}
                  className="mt-2 font-semibold underline underline-offset-2"
                >
                  Retry reference load
                </button>
              </div>
            ) : (
              <p className="py-8 text-center text-sm text-ink-500">
                Loading ranks, corps, and prerequisite courses…
              </p>
            )
          ) : (
            <>
              {error ? (
                <div
                  role="alert"
                  className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
                >
                  {error}
                </div>
              ) : null}

              <CourseEligibilityFields
                reference={reference}
                value={eligibility}
                onChange={setEligibility}
                currentCourseId={course.id}
              />
            </>
          )}
        </div>
      ) : null}
    </Modal>
  )
}
