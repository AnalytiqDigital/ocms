import { useEffect, useState } from 'react'
import {
  AlertCircle,
  LoaderCircle,
  Search,
  ShieldPlus,
  UserRoundCheck,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { Modal } from '@/components/Modal'
import { ApiError, fetchAllPages } from '@/lib/api'
import { courseApi } from '@/lib/courses'
import {
  OVERRIDE_JUSTIFICATION_MIN_LENGTH,
  nominationsApi,
  normalizeComment,
  validateOverrideJustification,
} from '@/lib/nominations'
import { personnelApi } from '@/lib/personnel'
import type { CourseSummary } from '@/types/courses'
import type { OfficerSummary } from '@/types/personnel'
import type { NominationDetail } from '@/types/workflow'

const BLOCKED_COURSE_STATUSES = new Set([
  'archived',
  'completed',
  'cancelled',
])

interface OverrideInjectDialogProps {
  initialCourseId?: string
  onClose: () => void
  onInjected: (detail: NominationDetail) => void
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message
  }
  return error instanceof Error ? error.message : fallback
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10)
}

export function OverrideInjectDialog({
  initialCourseId = '',
  onClose,
  onInjected,
}: OverrideInjectDialogProps) {
  const [courses, setCourses] = useState<CourseSummary[]>([])
  const [coursesLoading, setCoursesLoading] = useState(true)
  const [coursesError, setCoursesError] = useState<string | null>(null)

  const [courseId, setCourseId] = useState(initialCourseId)
  const [officerSearch, setOfficerSearch] = useState('')
  const [officers, setOfficers] = useState<OfficerSummary[]>([])
  const [officersLoading, setOfficersLoading] = useState(true)
  const [officersError, setOfficersError] = useState<string | null>(null)
  const [officerId, setOfficerId] = useState('')

  const [justification, setJustification] = useState('')
  const [approveDirectly, setApproveDirectly] = useState(false)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    setCoursesLoading(true)
    setCoursesError(null)
    fetchAllPages(
      (page) =>
        courseApi.list({ page, page_size: 100 }, controller.signal),
      controller.signal,
    )
      .then(({ items }) => {
        const today = todayIso()
        const overrideCourses = items.filter(
          (course) =>
            !BLOCKED_COURSE_STATUSES.has(course.status) &&
            (course.start_date === null || course.start_date >= today),
        )
        setCourses(overrideCourses)
        if (
          initialCourseId &&
          !overrideCourses.some((course) => course.id === initialCourseId)
        ) {
          setCourseId('')
        }
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setCoursesError(
          errorMessage(requestError, 'The course catalogue could not be loaded.'),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setCoursesLoading(false)
        }
      })
    return () => controller.abort()
  }, [initialCourseId])

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setOfficersLoading(true)
      setOfficersError(null)
      personnelApi
        .list(
          {
            q: officerSearch.trim() || undefined,
            is_active: true,
            page_size: 25,
          },
          controller.signal,
        )
        .then((response) => {
          setOfficers(response.items)
        })
        .catch((requestError: unknown) => {
          if (isAbortError(requestError)) return
          setOfficersError(
            errorMessage(
              requestError,
              'The officer register could not be loaded.',
            ),
          )
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setOfficersLoading(false)
          }
        })
    }, 300)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [officerSearch])

  const selectedCourse = courses.find((course) => course.id === courseId)
  const selectedOfficer = officers.find((officer) => officer.id === officerId)
  const cleaned = normalizeComment(justification)
  const justificationError =
    cleaned.length > 0 && cleaned.length < OVERRIDE_JUSTIFICATION_MIN_LENGTH
      ? `Use at least ${OVERRIDE_JUSTIFICATION_MIN_LENGTH} characters.`
      : null

  async function handleSubmit() {
    if (saving) {
      return
    }
    if (!courseId) {
      setFormError('Select the course receiving the override.')
      return
    }
    if (!officerId) {
      setFormError('Select the officer to inject.')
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
      const detail = await nominationsApi.injectOverride({
        course_id: courseId,
        officer_id: officerId,
        justification: cleaned,
        approve: approveDirectly,
      })
      onInjected(detail)
    } catch (requestError) {
      setFormError(
        errorMessage(requestError, 'The override injection failed.'),
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Manual nomination override"
      eyebrow="Command override"
      description="Inject an officer into a course without the standard eligibility screening. The action and justification are written to the audit trail."
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] leading-4 text-ink-500">
            {approveDirectly
              ? 'The officer is approved and placed on the roster immediately.'
              : 'The nomination enters the pool as submitted for review.'}
          </p>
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
              disabled={
                saving || !courseId || !officerId || !selectedCourse
              }
              className="ocms-btn-primary"
            >
              {saving ? (
                <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <ShieldPlus className="h-4 w-4" aria-hidden="true" />
              )}
              Inject officer
            </button>
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        <div>
          <label htmlFor="override-course" className="ocms-label">
            Course
          </label>
          <select
            id="override-course"
            value={courseId}
            onChange={(event) => {
              setCourseId(event.target.value)
              setFormError(null)
            }}
            disabled={coursesLoading || courses.length === 0}
            className="ocms-input"
          >
            <option value="">
              {coursesLoading ? 'Loading courses…' : 'Select a course'}
            </option>
            {courses.map((course) => (
              <option key={course.id} value={course.id}>
                {course.code} — {course.title}
              </option>
            ))}
          </select>
          <p className="mt-1.5 text-[11px] text-ink-500">
            Archived, completed, and already-started courses are excluded.
          </p>
          {coursesError ? (
            <p
              role="alert"
              className="mt-1.5 flex items-center gap-1 text-[11px] text-red-700"
            >
              <AlertCircle className="h-3 w-3" aria-hidden="true" />
              {coursesError}
            </p>
          ) : null}
        </div>

        <section aria-labelledby="override-officers-heading">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <h3
              id="override-officers-heading"
              className="text-xs font-semibold text-forest-900"
            >
              Officer
            </h3>
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-500"
                aria-hidden="true"
              />
              <input
                type="search"
                value={officerSearch}
                onChange={(event) => {
                  setOfficerSearch(event.target.value)
                  setOfficerId('')
                }}
                placeholder="Search name or service number"
                aria-label="Search officers for the override"
                className="ocms-input w-full py-2 pl-8 text-xs sm:w-56"
              />
            </div>
          </div>

          {officersError ? (
            <p
              role="alert"
              className="mt-2 flex items-center gap-1 text-[11px] text-red-700"
            >
              <AlertCircle className="h-3 w-3" aria-hidden="true" />
              {officersError}
            </p>
          ) : officersLoading ? (
            <p
              className="mt-2 flex items-center gap-1.5 rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-6 text-center text-[11px] text-ink-500"
              role="status"
            >
              <LoaderCircle
                className="h-3.5 w-3.5 animate-spin"
                aria-hidden="true"
              />
              Loading officers…
            </p>
          ) : officers.length === 0 ? (
            <div className="mt-2 rounded-lg border border-cream-200">
              <EmptyState
                icon={UserRoundCheck}
                compact
                title="No officers match this search"
                description="Adjust the search term to find the officer requiring the command override."
              />
            </div>
          ) : (
            <ul className="mt-2 max-h-56 space-y-1.5 overflow-y-auto pr-1">
              {officers.map((officer) => {
                const selected = officer.id === officerId
                return (
                  <li key={officer.id}>
                    <label
                      className={`flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2 transition-colors ${
                        selected
                          ? 'border-forest-700 bg-cream-50 ring-1 ring-forest-700/15'
                          : 'border-cream-200 bg-white hover:border-gold-400'
                      }`}
                    >
                      <input
                        type="radio"
                        name="override-officer"
                        value={officer.id}
                        checked={selected}
                        onChange={() => {
                          setOfficerId(officer.id)
                          setFormError(null)
                        }}
                        className="h-3.5 w-3.5 accent-forest-800"
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block text-xs font-semibold text-forest-900">
                          {officer.rank.abbreviation} {officer.full_name}
                        </span>
                        <span className="block text-[11px] text-ink-500">
                          {officer.service_number} · {officer.corps.name}
                        </span>
                      </span>
                    </label>
                  </li>
                )
              })}
            </ul>
          )}
        </section>

        <div>
          <label htmlFor="override-inject-justification" className="ocms-label">
            Justification
          </label>
          <textarea
            id="override-inject-justification"
            value={justification}
            onChange={(event) => {
              setJustification(event.target.value)
              setFormError(null)
            }}
            rows={3}
            maxLength={2000}
            placeholder="State the command authority direction for this placement."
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

        <label className="flex items-start gap-2 rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2.5">
          <input
            type="checkbox"
            checked={approveDirectly}
            onChange={(event) => setApproveDirectly(event.target.checked)}
            className="mt-0.5 h-3.5 w-3.5 accent-forest-800"
          />
          <span>
            <span className="block text-xs font-semibold text-forest-900">
              Approve and place on the roster immediately
            </span>
            <span className="block text-[11px] leading-4 text-ink-500">
              Leave unchecked to add the officer to the nomination pool as
              submitted for review.
            </span>
          </span>
        </label>

        {selectedOfficer && selectedCourse ? (
          <p className="rounded-lg border border-gold-300 bg-gold-200/25 px-3 py-2 text-[11px] leading-4 text-ink-700">
            <strong className="font-semibold text-forest-900">
              {selectedOfficer.rank.abbreviation}{' '}
              {selectedOfficer.full_name}
            </strong>{' '}
            will be forced onto {selectedCourse.code} with an exception-approved
            eligibility snapshot.
          </p>
        ) : null}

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
