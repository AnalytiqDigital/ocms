import { ChevronRight, FileCheck2, ShieldCheck } from 'lucide-react'

import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { formatDateTime } from '@/lib/format'
import { isExceptionCandidate } from '@/lib/eligibility'
import type {
  CourseEligibilityEvaluation,
  EligibilityCheckStatus,
} from '@/types/eligibility'

interface EligibilityResultsTableProps {
  evaluations: CourseEligibilityEvaluation[]
  loading?: boolean
  canApprove: boolean
  onDetails: (evaluation: CourseEligibilityEvaluation) => void
  onApprove: (evaluation: CourseEligibilityEvaluation) => void
}

const CHECK_STATUS_STYLES: Record<
  EligibilityCheckStatus,
  { dot: string; text: string; label: string }
> = {
  pass: { dot: 'bg-emerald-500', text: 'text-emerald-700', label: 'passed' },
  fail: { dot: 'bg-red-500', text: 'text-red-700', label: 'failed' },
  pending: { dot: 'bg-amber-500', text: 'text-amber-700', label: 'pending' },
  info: { dot: 'bg-ink-500', text: 'text-ink-500', label: 'informational' },
}

function CheckTally({
  checks,
}: {
  checks: CourseEligibilityEvaluation['checks']
}) {
  const counts = checks.reduce<Record<EligibilityCheckStatus, number>>(
    (tally, check) => {
      tally[check.status] += 1
      return tally
    },
    { pass: 0, fail: 0, pending: 0, info: 0 },
  )
  const statuses: EligibilityCheckStatus[] = ['fail', 'pending', 'pass']

  return (
    <div className="flex flex-wrap items-center gap-2">
      {statuses.map((status) => {
        const style = CHECK_STATUS_STYLES[status]
        return (
          <span
            key={status}
            className={`inline-flex items-center gap-1 text-[11px] font-semibold ${style.text}`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${style.dot}`}
              aria-hidden="true"
            />
            {counts[status]}
            <span className="sr-only"> checks {style.label}</span>
            <span className="font-normal text-ink-500">
              {status === 'fail'
                ? 'failed'
                : status === 'pending'
                  ? 'pending'
                  : 'passed'}
            </span>
          </span>
        )
      })}
    </div>
  )
}

function TableSkeleton() {
  return (
    <div className="space-y-3 p-5" aria-hidden="true">
      {[0, 1, 2, 3, 4].map((row) => (
        <div key={row} className="flex items-center gap-4">
          <div className="flex-1 space-y-2">
            <div className="h-3 w-2/5 animate-pulse rounded bg-cream-100" />
            <div className="h-2.5 w-1/4 animate-pulse rounded bg-cream-100" />
          </div>
          <div className="h-5 w-28 animate-pulse rounded-full bg-cream-100" />
          <div className="hidden h-4 w-40 animate-pulse rounded bg-cream-100 md:block" />
          <div className="h-8 w-16 animate-pulse rounded-lg bg-cream-100" />
        </div>
      ))}
    </div>
  )
}

function OfficerIdentity({
  evaluation,
}: {
  evaluation: CourseEligibilityEvaluation
}) {
  const { officer } = evaluation
  return (
    <>
      <p className="truncate text-[13px] font-semibold text-forest-900">
        {officer.full_name}
      </p>
      <p className="mt-0.5 text-[11px] text-ink-500">
        <span className="font-mono uppercase tracking-tight">
          {officer.service_number}
        </span>
        {' · '}
        {officer.rank.title} · {officer.corps.code}
        {officer.is_active ? null : (
          <span className="ml-1 text-red-700">· Inactive</span>
        )}
      </p>
    </>
  )
}

function ApproveButton({
  evaluation,
  onApprove,
}: {
  evaluation: CourseEligibilityEvaluation
  onApprove: (evaluation: CourseEligibilityEvaluation) => void
}) {
  return (
    <button
      type="button"
      onClick={() => onApprove(evaluation)}
      className="inline-flex items-center gap-1 rounded-lg border border-cream-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-forest-800 transition-colors hover:border-gold-400 hover:text-gold-700"
      aria-label={`Approve exception for ${evaluation.officer.full_name}`}
    >
      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
      Approve exception
    </button>
  )
}

export function EligibilityResultsTable({
  evaluations,
  loading = false,
  canApprove,
  onDetails,
  onApprove,
}: EligibilityResultsTableProps) {
  if (loading) {
    return (
      <div role="status" aria-label="Loading eligibility screening results">
        <TableSkeleton />
        <span className="sr-only">Loading eligibility screening results…</span>
      </div>
    )
  }

  return (
    <>
      <div className="hidden overflow-x-auto lg:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-cream-200 bg-cream-50/70 text-[10px] uppercase tracking-[0.12em] text-ink-500">
              <th scope="col" className="px-5 py-3 font-semibold">
                Officer
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Outcome
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Decision reason
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Checks
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Evaluated
              </th>
              <th scope="col" className="px-2 py-3">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cream-200/80">
            {evaluations.map((evaluation) => (
              <tr
                key={evaluation.id}
                className="transition-colors hover:bg-cream-50/70"
              >
                <td className="px-5 py-3.5">
                  <OfficerIdentity evaluation={evaluation} />
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <EligibilityCategoryBadge category={evaluation.category} />
                </td>
                <td className="px-5 py-3.5">
                  <p className="line-clamp-2 max-w-[26rem] text-[11px] leading-4 text-ink-600">
                    {evaluation.exception_reason
                      ? `Exception: ${evaluation.exception_reason}`
                      : evaluation.decision_reason}
                  </p>
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <CheckTally checks={evaluation.checks} />
                </td>
                <td className="whitespace-nowrap px-5 py-3.5 text-[11px] text-ink-500">
                  {formatDateTime(evaluation.evaluated_at)}
                </td>
                <td className="px-2 py-3.5">
                  <div className="flex items-center justify-end gap-1">
                    <button
                      type="button"
                      onClick={() => onDetails(evaluation)}
                      aria-label={`View eligibility detail for ${evaluation.officer.full_name}`}
                      className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800"
                    >
                      <ChevronRight className="h-4 w-4" aria-hidden="true" />
                    </button>
                    {canApprove && isExceptionCandidate(evaluation.category) ? (
                      <ApproveButton
                        evaluation={evaluation}
                        onApprove={onApprove}
                      />
                    ) : null}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="divide-y divide-cream-200 lg:hidden">
        {evaluations.map((evaluation) => (
          <li key={evaluation.id} className="px-4 py-4">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <OfficerIdentity evaluation={evaluation} />
              </div>
              <EligibilityCategoryBadge category={evaluation.category} />
            </div>
            <p className="mt-2 line-clamp-3 text-[11px] leading-4 text-ink-600">
              {evaluation.exception_reason
                ? `Exception: ${evaluation.exception_reason}`
                : evaluation.decision_reason}
            </p>
            <div className="mt-2">
              <CheckTally checks={evaluation.checks} />
            </div>
            <div className="mt-3 flex items-center justify-between gap-2">
              <p className="text-[10px] text-ink-500">
                {formatDateTime(evaluation.evaluated_at)}
              </p>
              <div className="flex items-center gap-2">
                {canApprove && isExceptionCandidate(evaluation.category) ? (
                  <ApproveButton
                    evaluation={evaluation}
                    onApprove={onApprove}
                  />
                ) : null}
                <button
                  type="button"
                  onClick={() => onDetails(evaluation)}
                  className="ocms-btn-secondary px-3 py-1.5 text-xs"
                >
                  <FileCheck2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Detail
                </button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </>
  )
}
