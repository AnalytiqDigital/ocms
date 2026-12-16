import { useEffect, useState } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  ClipboardCheck,
  History,
  LoaderCircle,
  Lock,
  MessageSquareText,
  Save,
  Send,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { FeedbackStatusBadge } from '@/components/assessment/AssessmentBadges'
import { ApiError } from '@/lib/api'
import {
  FEEDBACK_ACTION_LABELS,
  feedbackApi,
  formatAnswerValue,
  normaliseRemarks,
} from '@/lib/assessment'
import { formatDateTime } from '@/lib/format'
import type {
  FeedbackAnswerInput,
  FeedbackResponseDetail,
} from '@/types/assessment'

interface FeedbackDetailDialogProps {
  responseId: string
  canManage: boolean
  canPublish: boolean
  onClose: () => void
  onChanged: () => void
}

type BusyAction = 'review' | 'remarks' | 'answers' | 'publish' | null

export function FeedbackDetailDialog({
  responseId,
  canManage,
  canPublish,
  onClose,
  onChanged,
}: FeedbackDetailDialogProps) {
  const [detail, setDetail] = useState<FeedbackResponseDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  const [remarks, setRemarks] = useState('')
  const [comment, setComment] = useState('')
  const [answerEditReason, setAnswerEditReason] = useState('')
  const [editedAnswers, setEditedAnswers] = useState<
    Record<string, string | number | null>
  >({})
  const [busy, setBusy] = useState<BusyAction>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [confirmingPublish, setConfirmingPublish] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setLoadError(null)
    feedbackApi
      .get(responseId, controller.signal)
      .then((response) => {
        setDetail(response)
        setRemarks(response.internal_remarks)
        setEditedAnswers(
          Object.fromEntries(
            response.answers.map((answer) => [
              answer.question_id,
              answer.value,
            ]),
          ),
        )
      })
      .catch((requestError: unknown) => {
        if (requestError instanceof DOMException && requestError.name === 'AbortError') {
          return
        }
        setLoadError(
          requestError instanceof ApiError
            ? requestError.message
            : 'The feedback submission could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [responseId, attempt])

  function applyDetail(next: FeedbackResponseDetail) {
    setDetail(next)
    setRemarks(next.internal_remarks)
    setEditedAnswers(
      Object.fromEntries(
        next.answers.map((answer) => [answer.question_id, answer.value]),
      ),
    )
    setAnswerEditReason('')
    setComment('')
    setConfirmingPublish(false)
    onChanged()
  }

  function handleActionError(requestError: unknown, fallback: string) {
    setActionError(
      requestError instanceof ApiError ? requestError.message : fallback,
    )
  }

  async function handleReview() {
    setBusy('review')
    setActionError(null)
    try {
      applyDetail(await feedbackApi.review(responseId, comment))
    } catch (requestError) {
      handleActionError(
        requestError,
        'The submission could not be moved into review.',
      )
    } finally {
      setBusy(null)
    }
  }

  async function handleSaveRemarks() {
    if (!normaliseRemarks(remarks)) {
      setActionError('Enter internal remarks before saving.')
      return
    }
    setBusy('remarks')
    setActionError(null)
    try {
      applyDetail(await feedbackApi.updateRemarks(responseId, remarks))
    } catch (requestError) {
      handleActionError(requestError, 'Internal remarks could not be saved.')
    } finally {
      setBusy(null)
    }
  }

  async function handleSaveAnswers() {
    if (!detail) return
    if (!answerEditReason.trim()) {
      setActionError('Enter a reason for editing the officer’s answers.')
      return
    }

    const answers: FeedbackAnswerInput[] = detail.answers.map((answer) => {
      const value = editedAnswers[answer.question_id] ?? null
      if (answer.type === 'rating') {
        return {
          question_id: answer.question_id,
          rating: value === null || value === '' ? undefined : Number(value),
        }
      }
      if (answer.type === 'choice') {
        return {
          question_id: answer.question_id,
          choice: value === null ? '' : String(value),
        }
      }
      return {
        question_id: answer.question_id,
        text: value === null ? '' : String(value),
      }
    })

    setBusy('answers')
    setActionError(null)
    try {
      applyDetail(
        await feedbackApi.updateAnswers(
          responseId,
          answers,
          answerEditReason,
        ),
      )
    } catch (requestError) {
      handleActionError(
        requestError,
        'The edited answers could not be saved.',
      )
    } finally {
      setBusy(null)
    }
  }

  async function handlePublish() {
    if (answersDirty) {
      setActionError('Save your answer edits before final approval.')
      return
    }
    setBusy('publish')
    setActionError(null)
    try {
      applyDetail(await feedbackApi.publish(responseId, comment))
    } catch (requestError) {
      handleActionError(requestError, 'The feedback could not be published.')
    } finally {
      setBusy(null)
    }
  }

  const status = detail?.status ?? null
  const canReview = canManage && status === 'submitted'
  const underReview = status === 'under_review'
  const published = status === 'published'
  const canEditAnswers = canPublish && underReview
  const answersDirty =
    detail?.answers.some(
      (answer) =>
        (editedAnswers[answer.question_id] ?? null) !== answer.value,
    ) ?? false

  return (
    <Modal
      title="Feedback submission"
      description={
        detail
          ? `${detail.officer.rank.abbreviation} ${detail.officer.full_name} · ${detail.course.code}`
          : 'Loading submission…'
      }
      eyebrow="Feedback & assessments"
      width="xl"
      onClose={onClose}
      footer={
        <div className="flex justify-end">
          <button type="button" onClick={onClose} className="ocms-btn-secondary">
            Close
          </button>
        </div>
      }
    >
      {loading ? (
        <div
          className="flex items-center justify-center gap-2 py-12 text-sm text-ink-500"
          role="status"
        >
          <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading submission…
        </div>
      ) : loadError ? (
        <div className="py-10 text-center" role="alert">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h3 className="mt-4 text-sm font-semibold text-forest-900">
            Unable to load the submission
          </h3>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-5 text-ink-600">
            {loadError}
          </p>
          <button
            type="button"
            onClick={() => setAttempt((value) => value + 1)}
            className="ocms-btn-secondary mt-4"
          >
            Retry
          </button>
        </div>
      ) : detail ? (
        <div className="space-y-5">
          <section className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-cream-200 bg-cream-50/70 px-4 py-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <FeedbackStatusBadge status={detail.status} />
                <span className="text-[11px] font-medium text-ink-600">
                  {detail.template_title}
                </span>
              </div>
              <p className="mt-1.5 text-xs text-ink-600">
                Submitted {formatDateTime(detail.submitted_at)}
              </p>
            </div>
            <dl className="grid gap-1 text-right text-[11px] text-ink-500">
              <div>
                <dt className="inline">Reviewed: </dt>
                <dd className="inline text-ink-700">
                  {detail.reviewed_by ?? 'Not yet'}
                  {detail.reviewed_at
                    ? ` · ${formatDateTime(detail.reviewed_at)}`
                    : ''}
                </dd>
              </div>
              <div>
                <dt className="inline">Published: </dt>
                <dd className="inline text-ink-700">
                  {detail.published_by ?? 'Not yet'}
                  {detail.published_at
                    ? ` · ${formatDateTime(detail.published_at)}`
                    : ''}
                </dd>
              </div>
            </dl>
          </section>

          {!published ? (
            <p className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] leading-5 text-amber-800">
              <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Participant feedback is never published automatically. Staff must
              review it. A System Administrator can edit the answers and give
              final approval.
            </p>
          ) : null}

          <section aria-labelledby="feedback-answers">
            <h3
              id="feedback-answers"
              className="text-xs font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              Officer responses
            </h3>
            <ul className="mt-2 space-y-2">
              {detail.answers.map((answer) => {
                const value = editedAnswers[answer.question_id] ?? null
                return (
                  <li
                    key={answer.question_id}
                    className="rounded-lg border border-cream-200 bg-white px-3.5 py-2.5"
                  >
                    <p className="text-[11px] font-medium text-ink-500">
                      {answer.prompt}
                    </p>
                    {canEditAnswers && answer.type === 'rating' ? (
                      <select
                        value={value === null ? '' : String(value)}
                        onChange={(event) =>
                          setEditedAnswers((current) => ({
                            ...current,
                            [answer.question_id]:
                              event.target.value === ''
                                ? null
                                : Number(event.target.value),
                          }))
                        }
                        className="ocms-input mt-1.5"
                        aria-label={`Edit answer: ${answer.prompt}`}
                      >
                        <option value="">
                          {answer.required ? 'Select a rating' : 'No response'}
                        </option>
                        {Array.from(
                          {
                            length: answer.scale_max - answer.scale_min + 1,
                          },
                          (_, index) => answer.scale_min + index,
                        ).map((rating) => (
                          <option key={rating} value={rating}>
                            {rating}
                          </option>
                        ))}
                      </select>
                    ) : canEditAnswers && answer.type === 'choice' ? (
                      <select
                        value={value === null ? '' : String(value)}
                        onChange={(event) =>
                          setEditedAnswers((current) => ({
                            ...current,
                            [answer.question_id]: event.target.value || null,
                          }))
                        }
                        className="ocms-input mt-1.5"
                        aria-label={`Edit answer: ${answer.prompt}`}
                      >
                        <option value="">
                          {answer.required ? 'Choose an option' : 'No response'}
                        </option>
                        {answer.options.map((option) => (
                          <option key={option} value={option}>
                            {option}
                          </option>
                        ))}
                      </select>
                    ) : canEditAnswers ? (
                      <textarea
                        value={value === null ? '' : String(value)}
                        onChange={(event) =>
                          setEditedAnswers((current) => ({
                            ...current,
                            [answer.question_id]: event.target.value,
                          }))
                        }
                        rows={3}
                        maxLength={4000}
                        className="ocms-input mt-1.5 resize-none"
                        aria-label={`Edit answer: ${answer.prompt}`}
                      />
                    ) : (
                      <p className="mt-1 text-sm text-forest-900">
                        {formatAnswerValue(answer.value)}
                      </p>
                    )}
                  </li>
                )
              })}
            </ul>
            {canEditAnswers ? (
              <div className="mt-3 space-y-2 rounded-lg border border-gold-200 bg-gold-50/40 p-3">
                <label htmlFor="feedback-answer-edit-reason" className="ocms-label">
                  Reason for answer changes
                </label>
                <textarea
                  id="feedback-answer-edit-reason"
                  value={answerEditReason}
                  onChange={(event) => setAnswerEditReason(event.target.value)}
                  rows={2}
                  maxLength={2000}
                  className="ocms-input resize-none bg-white"
                  placeholder="Explain why the officer’s submitted answers are being edited."
                />
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={handleSaveAnswers}
                    disabled={
                      busy !== null ||
                      !answersDirty ||
                      !answerEditReason.trim()
                    }
                    className="ocms-btn-secondary px-3 py-1.5 text-xs"
                  >
                    {busy === 'answers' ? (
                      <LoaderCircle
                        className="h-3.5 w-3.5 animate-spin"
                        aria-hidden="true"
                      />
                    ) : (
                      <Save className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    Save answer edits
                  </button>
                </div>
              </div>
            ) : null}
          </section>

          <section aria-labelledby="feedback-remarks">
            <div className="flex items-center justify-between gap-3">
              <h3
                id="feedback-remarks"
                className="text-xs font-semibold uppercase tracking-[0.12em] text-ink-500"
              >
                Internal remarks
              </h3>
              <span className="text-[10px] uppercase tracking-[0.08em] text-ink-500">
                Never shown to the officer
              </span>
            </div>
            <textarea
              value={remarks}
              onChange={(event) => setRemarks(event.target.value)}
              rows={3}
              maxLength={2000}
              disabled={!underReview || !canManage}
              placeholder={
                underReview
                  ? 'Record moderation notes for the review file.'
                  : 'Internal remarks can be edited while the submission is under review.'
              }
              className="ocms-input mt-2 resize-none disabled:cursor-not-allowed disabled:bg-cream-100/70 disabled:text-ink-500"
            />
            {underReview && canManage ? (
              <div className="mt-2 flex justify-end">
                <button
                  type="button"
                  onClick={handleSaveRemarks}
                  disabled={busy !== null || remarks === detail.internal_remarks}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  {busy === 'remarks' ? (
                    <LoaderCircle
                      className="h-3.5 w-3.5 animate-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  Save remarks
                </button>
              </div>
            ) : null}
          </section>

          {(canReview || (canPublish && underReview)) && !published ? (
            <section className="space-y-2 rounded-lg border border-cream-200 bg-cream-50/60 p-3.5">
              <label htmlFor="feedback-action-comment" className="ocms-label">
                Administrative comment{' '}
                <span className="font-normal text-ink-500">(optional)</span>
              </label>
              <textarea
                id="feedback-action-comment"
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                rows={2}
                maxLength={2000}
                placeholder="Recorded in the publication audit trail."
                className="ocms-input resize-none bg-white"
              />

              {canReview ? (
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={handleReview}
                    disabled={busy !== null}
                    className="ocms-btn-primary px-3.5 py-2 text-xs"
                  >
                    {busy === 'review' ? (
                      <LoaderCircle
                        className="h-3.5 w-3.5 animate-spin"
                        aria-hidden="true"
                      />
                    ) : (
                      <ClipboardCheck
                        className="h-3.5 w-3.5"
                        aria-hidden="true"
                      />
                    )}
                    Start review
                  </button>
                </div>
              ) : null}

              {canPublish && underReview ? (
                confirmingPublish ? (
                  <div className="rounded-lg border border-amber-300 bg-amber-50 p-3">
                    <p className="text-xs leading-5 text-amber-900">
                      Final approval locks these answers and releases the feedback
                      to oversight reporting. This cannot be undone. Continue?
                    </p>
                    <div className="mt-2 flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setConfirmingPublish(false)}
                        disabled={busy !== null}
                        className="ocms-btn-secondary px-3 py-1.5 text-xs"
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        onClick={handlePublish}
                        disabled={busy !== null || answersDirty}
                        className="ocms-btn-primary px-3 py-1.5 text-xs"
                      >
                        {busy === 'publish' ? (
                          <LoaderCircle
                            className="h-3.5 w-3.5 animate-spin"
                            aria-hidden="true"
                          />
                        ) : (
                          <Send className="h-3.5 w-3.5" aria-hidden="true" />
                        )}
                        Approve & finalize
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex justify-end">
                    <button
                      type="button"
                      onClick={() => setConfirmingPublish(true)}
                      disabled={busy !== null || answersDirty}
                      className="ocms-btn-primary px-3.5 py-2 text-xs"
                    >
                      <Send className="h-3.5 w-3.5" aria-hidden="true" />
                      Approve & finalize
                    </button>
                  </div>
                )
              ) : null}
            </section>
          ) : null}

          {actionError ? (
            <p
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
            >
              {actionError}
            </p>
          ) : null}

          <section aria-labelledby="feedback-history">
            <h3
              id="feedback-history"
              className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.12em] text-ink-500"
            >
              <History className="h-3.5 w-3.5" aria-hidden="true" />
              Publication audit trail
            </h3>
            {detail.history.length === 0 ? (
              <p className="mt-2 rounded-lg border border-dashed border-cream-300 px-3 py-4 text-center text-[11px] text-ink-500">
                <MessageSquareText
                  className="mx-auto mb-1.5 h-4 w-4"
                  aria-hidden="true"
                />
                No review actions recorded yet.
              </p>
            ) : (
              <ol className="mt-2 space-y-2">
                {detail.history.map((entry) => (
                  <li
                    key={entry.id}
                    className="flex items-start gap-2.5 rounded-lg border border-cream-200 bg-white px-3 py-2"
                  >
                    <span
                      className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full ${
                        entry.action === 'published'
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-cream-100 text-ink-600'
                      }`}
                    >
                      {entry.action === 'published' ? (
                        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                      ) : (
                        <History className="h-3 w-3" aria-hidden="true" />
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[11px] font-semibold text-forest-900">
                        {FEEDBACK_ACTION_LABELS[entry.action]}
                      </p>
                      <p className="text-[10px] text-ink-500">
                        {entry.actor} · {entry.actor_role} ·{' '}
                        {formatDateTime(entry.created_at)}
                      </p>
                      {entry.comment ? (
                        <p className="mt-1 text-[11px] leading-5 text-ink-700">
                          {entry.comment}
                        </p>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>
      ) : null}
    </Modal>
  )
}
