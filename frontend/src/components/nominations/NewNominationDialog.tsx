import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  BadgeCheck,
  LoaderCircle,
  Search,
  UserRoundCheck,
  UsersRound,
} from 'lucide-react'

import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { EmptyState } from '@/components/EmptyState'
import { Modal } from '@/components/Modal'
import { ApiError, fetchAllPages } from '@/lib/api'
import { courseApi } from '@/lib/courses'
import { nominationsApi, normalizeComment } from '@/lib/nominations'
import type { CourseSummary, CourseStatus } from '@/types/courses'
import type { CourseEligibilityEvaluation } from '@/types/eligibility'
import type { NominationDetail } from '@/types/workflow'

const OPEN_STATUSES: CourseStatus[] = [
  'published',
  'upcoming',
  'open_for_nomination',
]
const MIN_JUSTIFICATION = 10
const COURSE_PAGE_SIZE = 100
const OFFICER_PAGE_SIZE = 25

interface NewNominationDialogProps {
  initialCourseId?: string
  initialOfficerId?: string
  onClose: () => void
  onCreated: (detail: NominationDetail) => void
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

export function NewNominationDialog({
  initialCourseId = '',
  initialOfficerId = '',
  onClose,
  onCreated,
}: NewNominationDialogProps) {
  const [courses, setCourses] = useState<CourseSummary[]>([])
  const [coursesLoading, setCoursesLoading] = useState(true)
  const [coursesError, setCoursesError] = useState<string | null>(null)

  const [courseId, setCourseId] = useState(initialCourseId)
  const [officers, setOfficers] = useState<CourseEligibilityEvaluation[]>([])
  const [officersLoading, setOfficersLoading] = useState(false)
  const [officersLoadingMore, setOfficersLoadingMore] = useState(false)
  const [officersError, setOfficersError] = useState<string | null>(null)
  const [officersPage, setOfficersPage] = useState(1)
  const [officersPages, setOfficersPages] = useState(0)
  const [officersTotal, setOfficersTotal] = useState(0)
  const [officerId, setOfficerId] = useState(initialOfficerId)
  const previousCourseId = useRef(courseId)

  const [search, setSearch] = useState('')
  const [justification, setJustification] = useState('')
  const [submit, setSubmit] = useState(true)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const eligibilityRefresh = useRef<{
    courseId: string
    promise: Promise<void>
  } | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    setCoursesLoading(true)
    setCoursesError(null)
    fetchAllPages(
      (page) =>
        courseApi.list(
          { page, page_size: COURSE_PAGE_SIZE },
          controller.signal,
        ),
      controller.signal,
    )
      .then(({ items }) => {
        const openCourses = items.filter((course) =>
          OPEN_STATUSES.includes(course.status),
        )
        setCourses(openCourses)
        if (
          initialCourseId &&
          !openCourses.some((course) => course.id === initialCourseId)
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
    if (previousCourseId.current !== courseId) {
      setOfficerId('')
      previousCourseId.current = courseId
    }
  }, [courseId])

  useEffect(() => {
    setOfficers([])
    setOfficersPage(1)
    setOfficersPages(0)
    setOfficersTotal(0)
    setOfficersError(null)
    if (!courseId) {
      setOfficersLoading(false)
      return
    }
    const controller = new AbortController()
    setOfficersLoading(true)
    let refresh =
      eligibilityRefresh.current?.courseId === courseId
        ? eligibilityRefresh.current.promise
        : undefined
    if (!refresh) {
      const request = nominationsApi
        .refreshEligibleOfficers(courseId, controller.signal)
        .then(() => undefined)
      refresh = request
      eligibilityRefresh.current = { courseId, promise: request }
      void request.catch(() => {
        if (eligibilityRefresh.current?.promise === request) {
          eligibilityRefresh.current = null
        }
      })
    }
    const timer = window.setTimeout(
      async () => {
        try {
          await refresh
          const response = await nominationsApi.eligibleOfficers(
            courseId,
            {
              q: search.trim() || undefined,
              page: 1,
              page_size: OFFICER_PAGE_SIZE,
            },
            controller.signal,
          )
          setOfficers(response.items)
          setOfficersPage(response.page)
          setOfficersPages(response.pages)
          setOfficersTotal(response.total)
        } catch (requestError: unknown) {
          if (isAbortError(requestError)) return
          setOfficersError(
            errorMessage(
              requestError,
              'The eligible officer list could not be loaded.',
            ),
          )
        } finally {
          if (!controller.signal.aborted) {
            setOfficersLoading(false)
          }
        }
      },
      search.trim() ? 300 : 0,
    )
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [courseId, search])

  async function handleLoadMore() {
    if (
      !courseId ||
      officersLoading ||
      officersLoadingMore ||
      officersPage >= officersPages
    ) {
      return
    }
    setOfficersLoadingMore(true)
    setOfficersError(null)
    try {
      const response = await nominationsApi.eligibleOfficers(courseId, {
        q: search.trim() || undefined,
        page: officersPage + 1,
        page_size: OFFICER_PAGE_SIZE,
      })
      setOfficers((current) => {
        const known = new Set(current.map((item) => item.id))
        return [
          ...current,
          ...response.items.filter((item) => !known.has(item.id)),
        ]
      })
      setOfficersPage(response.page)
      setOfficersPages(response.pages)
      setOfficersTotal(response.total)
    } catch (requestError) {
      if (isAbortError(requestError)) return
      setOfficersError(
        errorMessage(
          requestError,
          'More eligible officers could not be loaded.',
        ),
      )
    } finally {
      setOfficersLoadingMore(false)
    }
  }

  const selectedCourse = courses.find((course) => course.id === courseId)
  const cleanedJustification = normalizeComment(justification)
  const justificationError =
    cleanedJustification.length > 0 &&
    cleanedJustification.length < MIN_JUSTIFICATION
      ? `Use at least ${MIN_JUSTIFICATION} characters.`
      : null

  async function handleSubmit() {
    if (saving) {
      return
    }
    if (!courseId) {
      setFormError('Select the course receiving the nomination.')
      return
    }
    if (!officerId) {
      setFormError('Select an eligible officer from the list.')
      return
    }
    if (cleanedJustification.length < MIN_JUSTIFICATION) {
      setFormError(
        `Provide a nomination justification of at least ${MIN_JUSTIFICATION} characters.`,
      )
      return
    }
    setSaving(true)
    setFormError(null)
    try {
      const created = await nominationsApi.create({
        course_id: courseId,
        officer_id: officerId,
        justification: cleanedJustification,
        submit,
      })
      onCreated(created)
    } catch (requestError) {
      setFormError(
        errorMessage(requestError, 'The nomination could not be created.'),
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="New nomination"
      eyebrow="Nomination intake"
      description="Nominate an eligible officer for a published course. Eligibility is re-verified by the server before the record is saved."
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] leading-4 text-ink-500">
            {submit
              ? 'The nomination is submitted for review immediately.'
              : 'Saved as a draft; submit it when the justification is ready.'}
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
              disabled={saving || !courseId || !officerId}
              className="ocms-btn-primary"
            >
              {saving ? (
                <LoaderCircle
                  className="h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
              ) : (
                <UserRoundCheck className="h-4 w-4" aria-hidden="true" />
              )}
              {submit ? 'Submit nomination' : 'Save draft'}
            </button>
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        <div>
          <label htmlFor="nomination-course" className="ocms-label">
            Course
          </label>
          <select
            id="nomination-course"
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
            Only published, upcoming, and open-for-nomination courses accept
            nominations.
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

        {courseId ? (
          <section aria-labelledby="eligible-officers-heading">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <h3
                  id="eligible-officers-heading"
                  className="text-xs font-semibold text-forest-900"
                >
                  Eligible officers
                </h3>
                <p className="mt-0.5 text-[11px] text-ink-500">
                  {selectedCourse
                    ? `${selectedCourse.code} · officers without an active nomination`
                    : 'Eligible officers'}
                </p>
              </div>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-500"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search name or service number"
                  aria-label="Search eligible officers"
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
                Loading eligible officers…
              </p>
            ) : officers.length === 0 ? (
              <div className="mt-2 rounded-lg border border-cream-200">
                <EmptyState
                  icon={UsersRound}
                  compact
                  title={
                    search.trim()
                      ? 'No officers match this search'
                      : 'No eligible officers available'
                  }
                  description={
                    search.trim()
                      ? 'Adjust the search term or clear it to see the full eligible pool.'
                      : 'Run the eligibility assessment for this course, then nominate officers assessed as eligible or exception approved.'
                  }
                />
              </div>
            ) : (
              <>
                <ul className="mt-2 max-h-64 space-y-1.5 overflow-y-auto pr-1">
                  {officers.map((evaluation) => {
                    const selected = evaluation.officer.id === officerId
                    return (
                      <li key={evaluation.id}>
                        <label
                          className={`flex cursor-pointer items-center gap-3 rounded-lg border px-3 py-2 transition-colors ${
                            selected
                              ? 'border-forest-700 bg-cream-50 ring-1 ring-forest-700/15'
                              : 'border-cream-200 bg-white hover:border-gold-400'
                          }`}
                        >
                          <input
                            type="radio"
                            name="nomination-officer"
                            value={evaluation.officer.id}
                            checked={selected}
                            onChange={() => {
                              setOfficerId(evaluation.officer.id)
                              setFormError(null)
                            }}
                            className="h-3.5 w-3.5 accent-forest-800"
                          />
                          <span className="min-w-0 flex-1">
                            <span className="block text-xs font-semibold text-forest-900">
                              {evaluation.officer.rank.abbreviation}{' '}
                              {evaluation.officer.full_name}
                            </span>
                            <span className="block text-[11px] text-ink-500">
                              {evaluation.officer.service_number} ·{' '}
                              {evaluation.officer.corps.name}
                            </span>
                          </span>
                          <EligibilityCategoryBadge
                            category={evaluation.category}
                          />
                        </label>
                      </li>
                    )
                  })}
                </ul>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                  <p className="text-[11px] text-ink-500">
                    Showing {officers.length} of {officersTotal} eligible
                    officer{officersTotal === 1 ? '' : 's'}.
                  </p>
                  {officersPage < officersPages ? (
                    <button
                      type="button"
                      onClick={handleLoadMore}
                      disabled={officersLoadingMore}
                      className="ocms-btn-secondary px-3 py-1.5 text-xs"
                    >
                      {officersLoadingMore ? (
                        <LoaderCircle
                          className="h-3.5 w-3.5 animate-spin"
                          aria-hidden="true"
                        />
                      ) : null}
                      Load more
                    </button>
                  ) : null}
                </div>
              </>
            )}
          </section>
        ) : null}

        <div>
          <label htmlFor="nomination-justification" className="ocms-label">
            Justification
          </label>
          <textarea
            id="nomination-justification"
            value={justification}
            onChange={(event) => {
              setJustification(event.target.value)
              setFormError(null)
            }}
            rows={3}
            maxLength={2000}
            placeholder="State the operational reason, readiness benefit, or command requirement."
            className="ocms-input resize-y"
          />
          <p className="mt-1 flex items-center justify-between text-[11px] text-ink-500">
            <span>Minimum {MIN_JUSTIFICATION} characters.</span>
            <span>{cleanedJustification.length}/2000</span>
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
            checked={submit}
            onChange={(event) => setSubmit(event.target.checked)}
            className="mt-0.5 h-3.5 w-3.5 accent-forest-800"
          />
          <span>
            <span className="block text-xs font-semibold text-forest-900">
              Submit for review immediately
            </span>
            <span className="block text-[11px] leading-4 text-ink-500">
              Uncheck to keep the nomination as a draft you can complete later.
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
            <BadgeCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-forest-700" aria-hidden="true" />
            Submitting records an audit entry against your account. The
            approving authority sees the officer’s eligibility snapshot at the
            time of nomination.
          </p>
        )}
      </div>
    </Modal>
  )
}
