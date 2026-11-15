import { useEffect, useState } from 'react'
import {
  AlertCircle,
  Archive,
  BadgeCheck,
  CalendarDays,
  ClipboardCheck,
  Coins,
  FileText,
  Pencil,
  Send,
  UsersRound,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { CourseStatusBadge } from '@/components/courses/CourseStatusBadge'
import { ApiError } from '@/lib/api'
import {
  COURSE_STATUS_LABELS,
  MATERIAL_TYPE_LABELS,
  courseApi,
  formatMoney,
} from '@/lib/courses'
import { formatDateTime, formatServiceDate } from '@/lib/format'
import type { CourseDetail, CourseStatus } from '@/types/courses'

interface CourseDetailDialogProps {
  course: CourseDetail | null
  loading: boolean
  error: string | null
  canWrite: boolean
  canManageEligibility: boolean
  onClose: () => void
  onRetry: () => void
  onEdit: (course: CourseDetail) => void
  onConfigureEligibility: (course: CourseDetail) => void
  onChanged: (course: CourseDetail) => void
}

function DetailSkeleton() {
  return (
    <div className="space-y-4" aria-hidden="true">
      <div className="h-6 w-2/3 animate-pulse rounded bg-cream-100" />
      <div className="h-4 w-1/3 animate-pulse rounded bg-cream-100" />
      <div className="grid gap-3 sm:grid-cols-3">
        {[0, 1, 2].map((item) => (
          <div
            key={item}
            className="h-20 animate-pulse rounded-xl bg-cream-100"
          />
        ))}
      </div>
      <div className="h-40 animate-pulse rounded-xl bg-cream-100" />
      <div className="h-32 animate-pulse rounded-xl bg-cream-100" />
    </div>
  )
}

function Fact({
  label,
  value,
}: {
  label: string
  value: string
}) {
  return (
    <div className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2">
      <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
        {label}
      </p>
      <p className="mt-0.5 text-xs font-medium text-forest-900">{value}</p>
    </div>
  )
}

function Chip({
  primary,
  secondary,
}: {
  primary: string
  secondary?: string
}) {
  return (
    <span className="inline-flex flex-col rounded-lg border border-cream-200 bg-white px-2.5 py-1">
      <span className="text-[11px] font-semibold text-forest-900">
        {primary}
      </span>
      {secondary ? (
        <span className="text-[10px] text-ink-500">{secondary}</span>
      ) : null}
    </span>
  )
}

export function CourseDetailDialog({
  course,
  loading,
  error,
  canWrite,
  canManageEligibility,
  onClose,
  onRetry,
  onEdit,
  onConfigureEligibility,
  onChanged,
}: CourseDetailDialogProps) {
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionLoading, setActionLoading] = useState(false)
  const [targetStatus, setTargetStatus] = useState<CourseStatus | ''>('')

  useEffect(() => {
    setActionError(null)
    setTargetStatus('')
  }, [course?.id, course?.status])

  async function runAction(
    action: () => Promise<CourseDetail>,
    confirmMessage?: string,
  ) {
    if (confirmMessage && !window.confirm(confirmMessage)) {
      return
    }
    setActionError(null)
    setActionLoading(true)
    try {
      const updated = await action()
      onChanged(updated)
    } catch (requestError) {
      setActionError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The course status could not be updated.',
      )
    } finally {
      setActionLoading(false)
    }
  }

  function handleStatusChange() {
    if (!course || !targetStatus) {
      return
    }
    const target = targetStatus
    const confirmation =
      target === 'archived'
        ? `Archive "${course.title}"? The course history and records will be retained.`
        : target === 'cancelled'
          ? `Cancel "${course.title}"? The change will be recorded in the course lifecycle.`
          : undefined
    void runAction(() => courseApi.changeStatus(course.id, target), confirmation)
  }

  function handleArchive() {
    if (!course) return
    void runAction(
      () => courseApi.archive(course.id),
      `Archive "${course.title}"? The course history and records will be retained.`,
    )
  }

  function handlePublish() {
    if (!course) return
    void runAction(() => courseApi.publish(course.id))
  }

  const eligibility = course?.eligibility ?? null
  const otherTransitions =
    course?.allowed_transitions.filter(
      (status) => status !== 'published' && status !== 'archived',
    ) ?? []

  return (
    <Modal
      title={course ? course.code : 'Course record'}
      eyebrow="Course catalogue"
      description={
        course
          ? course.title
          : 'Eligibility, financials, and lifecycle for the selected course.'
      }
      width="xl"
      onClose={onClose}
      footer={
        course ? (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              {canWrite && course.status === 'draft' ? (
                <button
                  type="button"
                  onClick={handlePublish}
                  disabled={actionLoading}
                  className="ocms-btn-primary px-3 py-1.5 text-xs"
                >
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                  Publish course
                </button>
              ) : null}
              {canWrite && course.status !== 'archived' ? (
                <button
                  type="button"
                  onClick={handleArchive}
                  disabled={actionLoading}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                  Archive
                </button>
              ) : null}
              {canWrite &&
              otherTransitions.length > 0 &&
              course.status !== 'archived' ? (
                <div className="flex items-center gap-2">
                  <label
                    htmlFor="course-status-target"
                    className="text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                  >
                    Move to
                  </label>
                  <select
                    id="course-status-target"
                    value={targetStatus}
                    onChange={(event) =>
                      setTargetStatus(event.target.value as CourseStatus | '')
                    }
                    className="ocms-input w-auto bg-white py-1.5 text-xs"
                  >
                    <option value="">Select status</option>
                    {otherTransitions.map((status) => (
                      <option key={status} value={status}>
                        {COURSE_STATUS_LABELS[status]}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={handleStatusChange}
                    disabled={!targetStatus || actionLoading}
                    className="ocms-btn-secondary px-3 py-1.5 text-xs"
                  >
                    Apply
                  </button>
                </div>
              ) : null}
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              {canManageEligibility && course.status !== 'archived' ? (
                <button
                  type="button"
                  onClick={() => onConfigureEligibility(course)}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Configure eligibility
                </button>
              ) : null}
              {canWrite && course.status !== 'archived' ? (
                <button
                  type="button"
                  onClick={() => onEdit(course)}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                  Edit course
                </button>
              ) : null}
              <button
                type="button"
                onClick={onClose}
                className="ocms-btn-secondary px-3 py-1.5 text-xs"
              >
                Close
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
        <div role="status" aria-label="Loading course record">
          <DetailSkeleton />
          <span className="sr-only">Loading course record…</span>
        </div>
      ) : error ? (
        <div role="alert" className="px-2 py-10 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="mt-4 text-sm font-semibold text-forest-900">
            Unable to load the course record
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
            {error}
          </p>
          <button type="button" onClick={onRetry} className="ocms-btn-secondary mt-4">
            Retry
          </button>
        </div>
      ) : course ? (
        <div className="space-y-5">
          {actionError ? (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
            >
              {actionError}
            </div>
          ) : null}

          <div className="flex flex-wrap items-center gap-2">
            <CourseStatusBadge status={course.status} />
            <span className="inline-flex items-center gap-1 rounded-full bg-cream-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-600 ring-1 ring-cream-300">
              {course.category.code} · {course.category.name}
            </span>
            {course.eligibility_complete ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-emerald-700 ring-1 ring-emerald-200">
                <BadgeCheck className="h-3 w-3" aria-hidden="true" />
                Eligibility complete
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-amber-700 ring-1 ring-amber-200">
                <AlertCircle className="h-3 w-3" aria-hidden="true" />
                {course.eligibility_gaps.length} eligibility gap
                {course.eligibility_gaps.length === 1 ? '' : 's'}
              </span>
            )}
          </div>

          {course.description ? (
            <p className="text-sm leading-6 text-ink-700">{course.description}</p>
          ) : null}

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Fact label="Organising body" value={course.organising_body} />
            <Fact label="Slots" value={course.slots ? String(course.slots) : 'Not set'} />
            <Fact
              label="Legacy number"
              value={
                course.legacy_number !== null
                  ? `#${course.legacy_number}`
                  : 'Not assigned'
              }
            />
            <Fact
              label="Published"
              value={
                course.published_at
                  ? formatDateTime(course.published_at)
                  : 'Not published'
              }
            />
            <Fact
              label="Nominations open"
              value={formatServiceDate(course.nomination_open_date, 'Not set')}
            />
            <Fact
              label="Nominations close"
              value={formatServiceDate(course.nomination_close_date, 'Not set')}
            />
            <Fact
              label="Course start"
              value={formatServiceDate(course.start_date, 'Not scheduled')}
            />
            <Fact
              label="Course end"
              value={formatServiceDate(course.end_date, 'Not scheduled')}
            />
          </div>

          <section className="rounded-xl border border-cream-200 bg-white">
            <header className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 bg-cream-50/60 px-4 py-3">
              <div className="flex items-center gap-2">
                <ClipboardCheck className="h-4 w-4 text-forest-700" aria-hidden="true" />
                <h3 className="text-xs font-semibold uppercase tracking-[0.1em] text-forest-900">
                  Eligibility configuration
                </h3>
              </div>
              {!course.eligibility_complete ? (
                <p className="text-[11px] text-amber-800">
                  Missing: {course.eligibility_gaps.join(', ')}
                </p>
              ) : null}
            </header>
            {eligibility ? (
              <div className="space-y-4 px-4 py-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <p className="mb-1.5 flex items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                      <UsersRound className="h-3 w-3" aria-hidden="true" />
                      Eligible ranks
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {eligibility.eligible_ranks.map((rank) => (
                        <Chip
                          key={rank.id}
                          primary={rank.abbreviation}
                          secondary={rank.title}
                        />
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="mb-1.5 flex items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                      <UsersRound className="h-3 w-3" aria-hidden="true" />
                      Eligible corps
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {eligibility.eligible_corps.map((corps) => (
                        <Chip
                          key={corps.id}
                          primary={corps.code}
                          secondary={corps.name.replace('Nigerian Army ', '')}
                        />
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                      Officer types
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {eligibility.eligible_officer_types.length > 0 ? (
                        eligibility.eligible_officer_types.map((officerType) => (
                          <Chip
                            key={officerType.id}
                            primary={officerType.code}
                            secondary={officerType.name}
                          />
                        ))
                      ) : (
                        <p className="text-xs text-ink-500">All officer types</p>
                      )}
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <Fact
                      label="Min time in rank"
                      value={`${eligibility.min_time_in_rank_months} months`}
                    />
                    <Fact
                      label="Min service"
                      value={`${eligibility.min_years_of_service} years`}
                    />
                  </div>
                </div>

                {eligibility.additional_requirements ? (
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                      Additional requirements
                    </p>
                    <p className="mt-1 text-xs leading-5 text-ink-700">
                      {eligibility.additional_requirements}
                    </p>
                  </div>
                ) : null}

                <div>
                  <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                    Prerequisites
                  </p>
                  <ul className="space-y-1.5">
                    {eligibility.prerequisites.map((entry) => (
                      <li
                        key={entry.id}
                        className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-semibold text-forest-900">
                            {entry.prerequisite_course
                              ? `${entry.prerequisite_course.code} · ${entry.prerequisite_course.title}`
                              : entry.requirement}
                          </span>
                          {entry.is_mandatory ? (
                            <span className="rounded-full bg-gold-200/50 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.08em] text-gold-700">
                              Mandatory
                            </span>
                          ) : (
                            <span className="rounded-full bg-cream-100 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.08em] text-ink-500">
                              Optional
                            </span>
                          )}
                        </div>
                        {entry.prerequisite_course && entry.requirement ? (
                          <p className="mt-0.5 text-[11px] text-ink-600">
                            {entry.requirement}
                          </p>
                        ) : null}
                        {entry.notes ? (
                          <p className="mt-0.5 text-[11px] italic text-ink-500">
                            {entry.notes}
                          </p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            ) : (
              <p className="px-4 py-4 text-xs text-amber-800">
                No eligibility rules configured. Configure ranks, corps, and
                prerequisites before publication.
              </p>
            )}
          </section>

          <section className="rounded-xl border border-cream-200 bg-white">
            <header className="flex items-center gap-2 border-b border-cream-200 bg-cream-50/60 px-4 py-3">
              <Coins className="h-4 w-4 text-forest-700" aria-hidden="true" />
              <h3 className="text-xs font-semibold uppercase tracking-[0.1em] text-forest-900">
                Financial record
              </h3>
            </header>
            {course.financial ? (
              <div className="grid gap-3 px-4 py-4 sm:grid-cols-2 lg:grid-cols-4">
                <Fact
                  label="Course fee"
                  value={formatMoney(
                    course.financial.fee_amount,
                    course.financial.currency,
                  )}
                />
                <Fact
                  label="Allowance"
                  value={formatMoney(
                    course.financial.allowance_amount,
                    course.financial.currency,
                  )}
                />
                <Fact
                  label="Funding source"
                  value={course.financial.funding_source}
                />
                <Fact
                  label="Budget code"
                  value={course.financial.budget_code ?? 'Not assigned'}
                />
                {course.financial.remarks ? (
                  <p className="text-xs leading-5 text-ink-700 sm:col-span-2 lg:col-span-4">
                    {course.financial.remarks}
                  </p>
                ) : null}
              </div>
            ) : (
              <p className="px-4 py-4 text-xs text-amber-800">
                No financial record captured. A financial record is required
                before publication.
              </p>
            )}
          </section>

          <section className="rounded-xl border border-cream-200 bg-white">
            <header className="flex flex-wrap items-center justify-between gap-2 border-b border-cream-200 bg-cream-50/60 px-4 py-3">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-forest-700" aria-hidden="true" />
                <h3 className="text-xs font-semibold uppercase tracking-[0.1em] text-forest-900">
                  Learning materials
                </h3>
              </div>
              <span className="text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                {course.materials.length} item
                {course.materials.length === 1 ? '' : 's'}
              </span>
            </header>
            {course.materials.length > 0 ? (
              <ul className="divide-y divide-cream-200">
                {course.materials.map((material) => (
                  <li
                    key={material.id}
                    className="flex flex-wrap items-start justify-between gap-2 px-4 py-3"
                  >
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-forest-900">
                        {material.title}
                      </p>
                      <p className="mt-0.5 text-[11px] text-ink-500">
                        {MATERIAL_TYPE_LABELS[material.material_type]}
                        {material.reference ? ` · ${material.reference}` : ''}
                      </p>
                      {material.description ? (
                        <p className="mt-1 text-[11px] leading-4 text-ink-600">
                          {material.description}
                        </p>
                      ) : null}
                    </div>
                    {material.is_required ? (
                      <span className="rounded-full bg-gold-200/50 px-2 py-0.5 text-[9px] font-semibold uppercase tracking-[0.08em] text-gold-700">
                        Required
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="px-4 py-4 text-xs text-ink-500">
                No learning materials attached to this course.
              </p>
            )}
          </section>

          <div className="flex flex-wrap items-center gap-4 border-t border-cream-200 pt-3 text-[10px] uppercase tracking-[0.1em] text-ink-500">
            <span className="inline-flex items-center gap-1">
              <CalendarDays className="h-3 w-3" aria-hidden="true" />
              Created {formatDateTime(course.created_at)}
            </span>
            <span>Updated {formatDateTime(course.updated_at)}</span>
            {course.archived_at ? (
              <span>Archived {formatDateTime(course.archived_at)}</span>
            ) : null}
          </div>
        </div>
      ) : null}
    </Modal>
  )
}
