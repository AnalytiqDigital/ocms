import {
  BadgeCheck,
  CheckCircle2,
  Clock3,
  Info,
  ShieldCheck,
  UserRound,
  XCircle,
} from 'lucide-react'

import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { Modal } from '@/components/Modal'
import { formatDateTime } from '@/lib/format'
import {
  ELIGIBILITY_CHECK_LABELS,
  ELIGIBILITY_CHECK_TONES,
  isExceptionCandidate,
} from '@/lib/eligibility'
import type {
  CourseEligibilityEvaluation,
  EligibilityCheckStatus,
} from '@/types/eligibility'

interface EligibilityDetailDialogProps {
  evaluation: CourseEligibilityEvaluation
  canApprove: boolean
  onClose: () => void
  onApprove: (evaluation: CourseEligibilityEvaluation) => void
}

const CHECK_ICONS: Record<EligibilityCheckStatus, typeof CheckCircle2> = {
  pass: CheckCircle2,
  fail: XCircle,
  pending: Clock3,
  info: Info,
}

export function EligibilityDetailDialog({
  evaluation,
  canApprove,
  onClose,
  onApprove,
}: EligibilityDetailDialogProps) {
  const { officer } = evaluation

  return (
    <Modal
      title="Eligibility assessment"
      eyebrow="Screening detail"
      description={`${officer.full_name} · ${officer.service_number}`}
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-ink-500">
            Evaluated {formatDateTime(evaluation.evaluated_at)}
            {evaluation.evaluated_by
              ? ` by ${evaluation.evaluated_by}`
              : ''}
          </p>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="ocms-btn-secondary"
            >
              Close
            </button>
            {canApprove && isExceptionCandidate(evaluation.category) ? (
              <button
                type="button"
                onClick={() => onApprove(evaluation)}
                className="ocms-btn-primary"
              >
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Approve exception
              </button>
            ) : null}
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <EligibilityCategoryBadge category={evaluation.category} />
          <span className="inline-flex items-center gap-1 text-[11px] text-ink-500">
            <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
            {officer.rank.title} · {officer.corps.name}
            {officer.officer_type ? ` · ${officer.officer_type.name}` : ''}
          </span>
        </div>

        <div
          className={`rounded-lg border px-4 py-3 text-xs leading-5 ${
            evaluation.category === 'eligible'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
              : evaluation.category === 'exception_approved'
                ? 'border-indigo-200 bg-indigo-50 text-indigo-900'
                : 'border-amber-200 bg-amber-50 text-amber-900'
          }`}
        >
          <p>{evaluation.decision_reason}</p>
        </div>

        {evaluation.exception_reason ? (
          <div className="rounded-lg border border-indigo-200 bg-indigo-50/60 px-4 py-3">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-indigo-800">
              <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Exception audit record
            </p>
            <p className="mt-1.5 text-xs leading-5 text-indigo-950">
              {evaluation.exception_reason}
            </p>
            <p className="mt-1 text-[11px] text-indigo-700">
              {evaluation.exception_approved_by ?? 'Approving authority'}
              {evaluation.exception_approved_at
                ? ` · ${formatDateTime(evaluation.exception_approved_at)}`
                : ''}
            </p>
          </div>
        ) : null}

        <section aria-labelledby="eligibility-checks-heading">
          <h3
            id="eligibility-checks-heading"
            className="text-xs font-semibold text-forest-900"
          >
            Criteria checks
          </h3>
          <ul className="mt-2 space-y-2">
            {evaluation.checks.map((check) => {
              const Icon = CHECK_ICONS[check.status]
              return (
                <li
                  key={check.code}
                  className="flex items-start gap-3 rounded-lg border border-cream-200 bg-cream-50/50 px-3 py-2.5"
                >
                  <span
                    className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ring-1 ${ELIGIBILITY_CHECK_TONES[check.status]}`}
                  >
                    <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-[12px] font-semibold text-forest-900">
                        {check.label}
                      </p>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] ring-1 ${ELIGIBILITY_CHECK_TONES[check.status]}`}
                      >
                        {ELIGIBILITY_CHECK_LABELS[check.status]}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[11px] leading-4 text-ink-600">
                      {check.detail}
                    </p>
                  </div>
                </li>
              )
            })}
          </ul>
        </section>
      </div>
    </Modal>
  )
}
