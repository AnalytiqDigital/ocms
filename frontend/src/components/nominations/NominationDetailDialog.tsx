import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  BadgeCheck,
  CalendarClock,
  CheckCircle2,
  History,
  LoaderCircle,
  RotateCcw,
  ShieldCheck,
  UserMinus,
  UserRound,
  XCircle,
} from 'lucide-react'

import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { Modal } from '@/components/Modal'
import { NominationStatusBadge } from '@/components/nominations/NominationStatusBadge'
import { OverrideRemoveDialog } from '@/components/nominations/OverrideRemoveDialog'
import { ApiError } from '@/lib/api'
import { formatDateTime } from '@/lib/format'
import {
  NOMINATION_ACTION_LABELS,
  NOMINATION_TRANSITION_LABELS,
  actionTone,
  isRemovableNomination,
  nominationsApi,
  validateDecisionComment,
} from '@/lib/nominations'
import type {
  NominationAction,
  NominationDetail,
} from '@/types/workflow'

interface NominationDetailDialogProps {
  nominationId: string
  canOverride: boolean
  onClose: () => void
  onUpdated: (detail: NominationDetail) => void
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

export function NominationDetailDialog({
  nominationId,
  canOverride,
  onClose,
  onUpdated,
}: NominationDetailDialogProps) {
  const [detail, setDetail] = useState<NominationDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  const [comment, setComment] = useState('')
  const [pendingAction, setPendingAction] = useState<NominationAction | null>(
    null,
  )
  const [actionError, setActionError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [overrideOpen, setOverrideOpen] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setLoadError(null)
    nominationsApi
      .get(nominationId, controller.signal)
      .then((result) => {
        setDetail(result)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setLoadError(
          errorMessage(
            requestError,
            'The nomination record could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [nominationId, attempt])

  const actions = detail?.available_actions ?? []
  const commentError = pendingAction
    ? validateDecisionComment(pendingAction, comment)
    : null

  async function handleAction(action: NominationAction) {
    if (!detail || pendingAction) {
      return
    }
    const validation = validateDecisionComment(action, comment)
    if (validation) {
      setActionError(validation)
      return
    }
    setPendingAction(action)
    setActionError(null)
    setNotice(null)
    try {
      const updated = await nominationsApi.transition(
        detail.id,
        action,
        comment,
      )
      setDetail(updated)
      setComment('')
      setNotice(
        `${NOMINATION_TRANSITION_LABELS[action] ?? NOMINATION_ACTION_LABELS[action]} recorded for ${updated.officer.full_name}.`,
      )
      onUpdated(updated)
    } catch (requestError) {
      setActionError(
        errorMessage(
          requestError,
          'The workflow action could not be completed.',
        ),
      )
    } finally {
      setPendingAction(null)
    }
  }

  function handleOverrideRemoved(updated: NominationDetail) {
    setOverrideOpen(false)
    setDetail(updated)
    setComment('')
    setNotice(
      `Manual override recorded: ${updated.officer.full_name} removed from ${updated.course.code}.`,
    )
    onUpdated(updated)
  }

  return (
    <>
    <Modal
      title={detail ? detail.officer.full_name : 'Nomination record'}
      eyebrow="Nomination workflow"
      description={
        detail
          ? `${detail.course.code} — ${detail.course.title}`
          : 'Loading the nomination audit trail…'
      }
      width="xl"
      onClose={onClose}
      footer={
        detail ? (
          <div className="space-y-3">
            <div>
              <label htmlFor="workflow-comment" className="ocms-label">
                Decision comment
              </label>
              <textarea
                id="workflow-comment"
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                rows={2}
                maxLength={2000}
                placeholder="Record the reasoning for the approval authority (required for rejection or return)."
                className="ocms-input resize-y"
                disabled={pendingAction !== null || actions.length === 0}
              />
              <p className="mt-1 text-[11px] text-ink-500">
                {actions.length === 0
                  ? 'No further workflow actions are available to your account at this status.'
                  : 'Rejections and returns require at least 10 characters. All decisions are written to the audit trail.'}
              </p>
              {actionError ? (
                <p
                  role="alert"
                  className="mt-1 flex items-center gap-1 text-[11px] text-red-700"
                >
                  <AlertCircle className="h-3 w-3" aria-hidden="true" />
                  {actionError}
                </p>
              ) : commentError ? (
                <p className="mt-1 text-[11px] text-amber-700">{commentError}</p>
              ) : null}
            </div>
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-[11px] text-ink-500">
                {notice ? (
                  <span className="inline-flex items-center gap-1 text-emerald-700">
                    <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    {notice}
                  </span>
                ) : (
                  'Status changes are immediate and auditable.'
                )}
              </p>
              <div className="flex flex-wrap justify-end gap-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="ocms-btn-secondary"
                >
                  Close
                </button>
                {canOverride && isRemovableNomination(detail.status) ? (
                  <button
                    type="button"
                    onClick={() => setOverrideOpen(true)}
                    disabled={pendingAction !== null}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-white px-3 py-2 text-xs font-semibold text-red-700 transition-colors hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    <UserMinus className="h-3.5 w-3.5" aria-hidden="true" />
                    Remove by override
                  </button>
                ) : null}
                {actions.map((action) => (
                  <button
                    key={action}
                    type="button"
                    onClick={() => handleAction(action)}
                    disabled={pendingAction !== null}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${actionTone(action)}`}
                  >
                    {pendingAction === action ? (
                      <LoaderCircle
                        className="h-3.5 w-3.5 animate-spin"
                        aria-hidden="true"
                      />
                    ) : null}
                    {NOMINATION_TRANSITION_LABELS[action] ?? action}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : null
      }
    >
      {loadError ? (
        <div className="py-8 text-center" role="alert">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="mt-4 text-sm font-semibold text-forest-900">
            Unable to load the nomination
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
            {loadError}
          </p>
          <button
            type="button"
            onClick={() => setAttempt((value) => value + 1)}
            className="ocms-btn-secondary mt-4"
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            Retry
          </button>
        </div>
      ) : loading || !detail ? (
        <div
          className="flex items-center justify-center gap-2 py-10 text-xs text-ink-500"
          role="status"
        >
          <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading the nomination record…
        </div>
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <NominationStatusBadge status={detail.status} />
            <EligibilityCategoryBadge category={detail.eligibility_category} />
            <span className="inline-flex items-center gap-1 text-[11px] text-ink-500">
              <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
              {detail.officer.rank.title} · {detail.officer.corps.name}
              {detail.officer.officer_type
                ? ` · ${detail.officer.officer_type.name}`
                : ''}
            </span>
            <span className="text-[11px] text-ink-500">
              {detail.officer.service_number}
            </span>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            <div className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2.5">
              <p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                Nomination justification
              </p>
              <p className="mt-1 text-xs leading-5 text-ink-700">
                {detail.justification}
              </p>
            </div>
            <div className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2.5">
              <p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                Eligibility snapshot
              </p>
              <p className="mt-1 text-xs leading-5 text-ink-700">
                {detail.eligibility_reason}
              </p>
            </div>
          </div>

          {detail.decision_comment ? (
            <div className="rounded-lg border border-gold-300 bg-gold-200/25 px-3 py-2.5">
              <p className="text-[10px] font-semibold uppercase tracking-[0.1em] text-gold-600">
                Latest decision comment
              </p>
              <p className="mt-1 text-xs leading-5 text-ink-700">
                {detail.decision_comment}
              </p>
            </div>
          ) : null}

          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {[
              ['Nominated by', detail.nominated_by ?? 'Not recorded'],
              ['Submitted', formatDateTime(detail.submitted_at)],
              ['Decision authority', detail.approved_by ?? 'Pending'],
              ['Decided', formatDateTime(detail.decided_at)],
            ].map(([label, value]) => (
              <div
                key={label}
                className="rounded-lg border border-cream-200 bg-white px-3 py-2"
              >
                <p className="text-[10px] uppercase tracking-[0.08em] text-ink-500">
                  {label}
                </p>
                <p className="mt-0.5 text-[11px] font-medium text-forest-900">
                  {value}
                </p>
              </div>
            ))}
          </div>

          {detail.assignment_id ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-xs text-emerald-900">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Course assignment generated automatically on approval.
              </span>
              <Link
                to={`/course-assignments?course=${detail.course.id}`}
                className="font-semibold underline decoration-emerald-400 underline-offset-2"
              >
                View roster
              </Link>
            </div>
          ) : null}

          <section aria-labelledby="nomination-audit-trail">
            <h3
              id="nomination-audit-trail"
              className="flex items-center gap-1.5 text-xs font-semibold text-forest-900"
            >
              <History className="h-3.5 w-3.5" aria-hidden="true" />
              Approval history
            </h3>
            <ol className="mt-2 space-y-0">
              {detail.history.map((entry, index) => (
                <li key={entry.id} className="flex gap-3">
                  <div className="flex flex-col items-center">
                    <span
                      className={`mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ring-1 ${
                        entry.action === 'approved'
                          ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                          : entry.action === 'rejected'
                            ? 'bg-red-50 text-red-700 ring-red-200'
                            : entry.action === 'returned'
                              ? 'bg-orange-50 text-orange-700 ring-orange-200'
                              : 'bg-cream-50 text-forest-700 ring-cream-300'
                      }`}
                    >
                      {entry.action === 'approved' ? (
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : entry.action === 'rejected' ? (
                        <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : entry.action === 'returned' ? (
                        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                    </span>
                    {index < detail.history.length - 1 ? (
                      <span className="w-px flex-1 bg-cream-300" aria-hidden="true" />
                    ) : null}
                  </div>
                  <div className="flex-1 pb-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-xs font-semibold text-forest-900">
                        {NOMINATION_ACTION_LABELS[entry.action]}
                      </p>
                      <p className="text-[10px] text-ink-500">
                        {formatDateTime(entry.created_at)}
                      </p>
                    </div>
                    <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-ink-500">
                      <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                      {entry.actor}
                      {entry.actor_role ? ` · ${entry.actor_role}` : ''}
                      {entry.from_status
                        ? ` · ${entry.from_status.replaceAll('_', ' ')} → ${entry.to_status.replaceAll('_', ' ')}`
                        : ''}
                    </p>
                    {entry.comment ? (
                      <p className="mt-1 rounded-lg bg-cream-50 px-2.5 py-1.5 text-[11px] leading-4 text-ink-700">
                        {entry.comment}
                      </p>
                    ) : null}
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </div>
      )}
    </Modal>
      {overrideOpen && detail ? (
        <OverrideRemoveDialog
          course={detail.course}
          officerId={detail.officer.id}
          officerName={`${detail.officer.rank.abbreviation} ${detail.officer.full_name}`}
          onClose={() => setOverrideOpen(false)}
          onRemoved={handleOverrideRemoved}
        />
      ) : null}
    </>
  )
}
