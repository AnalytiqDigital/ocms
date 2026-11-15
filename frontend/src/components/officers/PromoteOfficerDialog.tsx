import { useEffect, useId, useState, type FormEvent } from 'react'
import { Award, LoaderCircle, TrendingUp } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import { personnelApi } from '@/lib/personnel'
import type {
  OfficerDetail,
  OfficerPromotionResult,
  PersonnelReference,
  Rank,
} from '@/types/personnel'

interface PromoteOfficerDialogProps {
  officer: OfficerDetail
  onClose: () => void
  onPromoted: (result: OfficerPromotionResult) => void
}

function todayIso(): string {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 10)
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function seniorRanks(ranks: Rank[], current: Rank): Rank[] {
  return ranks
    .filter((rank) => rank.precedence > current.precedence)
    .sort((first, second) => first.precedence - second.precedence)
}

export function PromoteOfficerDialog({
  officer,
  onClose,
  onPromoted,
}: PromoteOfficerDialogProps) {
  const formId = useId()
  const [reference, setReference] = useState<PersonnelReference | null>(null)
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [referenceAttempt, setReferenceAttempt] = useState(0)
  const [rankId, setRankId] = useState('')
  const [effectiveDate, setEffectiveDate] = useState(todayIso())
  const [promotionType, setPromotionType] = useState<
    'substantive' | 'acting' | 'brevet'
  >('substantive')
  const [authority, setAuthority] = useState('')
  const [remarks, setRemarks] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setReferenceError(null)
    personnelApi
      .reference(controller.signal)
      .then((data) => {
        setReference(data)
        const options = seniorRanks(data.ranks, officer.rank)
        setRankId((current) => current || (options[0]?.id ?? ''))
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          requestError instanceof Error
            ? requestError.message
            : 'Ranks could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [officer.rank, referenceAttempt])

  const options = reference ? seniorRanks(reference.ranks, officer.rank) : []
  const nextRank = options[0]

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    if (!rankId) {
      setError('Select the rank the officer is being promoted to.')
      return
    }
    if (!effectiveDate) {
      setError('Provide the effective date of the promotion.')
      return
    }

    setSubmitting(true)
    try {
      const result = await personnelApi.promote(officer.id, {
        rank_id: rankId,
        effective_date: effectiveDate,
        promotion_type: promotionType,
        authority: authority.trim() || null,
        remarks: remarks.trim(),
      })
      onPromoted(result)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The promotion could not be recorded. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      title="Promote officer"
      eyebrow="Personnel registry"
      description="Record a promotion. The officer's rank, rank history, and promotion history are updated, time in rank resets to zero, and course eligibility is rechecked."
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-ink-500">
            History entries are appended and never overwritten.
          </p>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="ocms-btn-secondary">
              Cancel
            </button>
            <button
              type="submit"
              form={formId}
              disabled={submitting || !nextRank}
              className="ocms-btn-primary"
            >
              {submitting ? (
                <LoaderCircle
                  className="h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
              ) : (
                <Award className="h-4 w-4" aria-hidden="true" />
              )}
              Record promotion
            </button>
          </div>
        </div>
      }
    >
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
              Retry rank load
            </button>
          </div>
        ) : (
          <p className="py-10 text-center text-sm text-ink-500">
            Loading ranks and promotion history…
          </p>
        )
      ) : options.length === 0 ? (
        <div className="flex gap-3 rounded-xl border border-cream-300 bg-cream-100/70 p-4">
          <TrendingUp
            className="mt-0.5 h-4 w-4 shrink-0 text-ink-500"
            aria-hidden="true"
          />
          <div>
            <p className="text-sm font-semibold text-forest-900">
              No senior rank available
            </p>
            <p className="mt-1 text-xs leading-5 text-ink-600">
              {officer.full_name} already holds the most senior rank in the
              catalogue, so no promotion can be recorded.
            </p>
          </div>
        </div>
      ) : (
        <form id={formId} onSubmit={handleSubmit} className="space-y-5">
          {error ? (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
            >
              {error}
            </div>
          ) : null}

          <div className="rounded-xl border border-cream-200 bg-cream-50/60 p-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-gold-600">
              Current rank
            </p>
            <p className="mt-1 text-sm font-semibold text-forest-900">
              {officer.rank.title} ({officer.rank.abbreviation}) ·{' '}
              {officer.rank.category === 'commissioned'
                ? 'Commissioned'
                : 'Non-commissioned'}
            </p>
            <p className="mt-1 text-[11px] text-ink-500">
              Service no. {officer.service_number} · Intake{' '}
              {officer.intake_number}
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="promotion-rank" className="ocms-label">
                New rank
                <span className="ml-0.5 text-red-600" aria-hidden="true">
                  *
                </span>
              </label>
              <select
                id="promotion-rank"
                value={rankId}
                onChange={(event) => setRankId(event.target.value)}
                className="ocms-input bg-white"
                required
              >
                {options.map((rank) => (
                  <option key={rank.id} value={rank.id}>
                    {rank.abbreviation} · {rank.title}
                  </option>
                ))}
              </select>
              {nextRank ? (
                <p className="mt-1 text-[11px] text-ink-500">
                  Next rank in the order of precedence: {nextRank.title}.
                </p>
              ) : null}
            </div>
            <div>
              <label htmlFor="promotion-date" className="ocms-label">
                Effective date
                <span className="ml-0.5 text-red-600" aria-hidden="true">
                  *
                </span>
              </label>
              <input
                id="promotion-date"
                type="date"
                max={todayIso()}
                value={effectiveDate}
                onChange={(event) => setEffectiveDate(event.target.value)}
                className="ocms-input bg-white"
                required
              />
              <p className="mt-1 text-[11px] text-ink-500">
                Time in rank is measured from this date.
              </p>
            </div>
            <div>
              <label htmlFor="promotion-type" className="ocms-label">
                Promotion type
              </label>
              <select
                id="promotion-type"
                value={promotionType}
                onChange={(event) =>
                  setPromotionType(
                    event.target.value as
                      | 'substantive'
                      | 'acting'
                      | 'brevet',
                  )
                }
                className="ocms-input bg-white"
              >
                <option value="substantive">Substantive</option>
                <option value="acting">Acting</option>
                <option value="brevet">Brevet</option>
              </select>
            </div>
            <div>
              <label htmlFor="promotion-authority" className="ocms-label">
                Promotion authority
              </label>
              <input
                id="promotion-authority"
                value={authority}
                onChange={(event) => setAuthority(event.target.value)}
                className="ocms-input"
                placeholder="e.g. Army Council 12/2026"
                maxLength={150}
              />
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="promotion-remarks" className="ocms-label">
                Remarks
              </label>
              <textarea
                id="promotion-remarks"
                value={remarks}
                onChange={(event) => setRemarks(event.target.value)}
                className="ocms-input min-h-20"
                placeholder="Promotion board or command reference notes"
                maxLength={1000}
              />
            </div>
          </div>

          <div className="rounded-xl border border-gold-200 bg-gold-200/20 p-4">
            <p className="text-xs font-semibold text-forest-900">
              What happens on save
            </p>
            <ul className="mt-2 space-y-1 text-[11px] leading-5 text-ink-600">
              <li>• Current rank changes to the selected rank.</li>
              <li>
                • The promotion date is recorded and time in rank resets to
                zero.
              </li>
              <li>
                • Immutable rank and promotion history entries are appended.
              </li>
              <li>
                • Active courses are rechecked and newly available courses are
                flagged.
              </li>
            </ul>
          </div>
        </form>
      )}
    </Modal>
  )
}
