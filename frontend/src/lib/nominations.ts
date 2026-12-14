import { apiRequest } from '@/lib/api'
import type { CourseEligibilityResults } from '@/types/eligibility'
import type {
  EligibleOfficerListResponse,
  Nomination,
  NominationAction,
  NominationCreateInput,
  NominationDetail,
  NominationListResponse,
  NominationOverrideInjectInput,
  NominationOverrideRemoveInput,
  NominationQuery,
  NominationStatus,
  NominationSummary,
} from '@/types/workflow'

export const NOMINATION_STATUS_LABELS: Record<NominationStatus, string> = {
  draft: 'Draft',
  submitted: 'Submitted',
  under_review: 'Under review',
  recommended: 'Recommended',
  approved: 'Approved',
  rejected: 'Rejected',
  returned_for_correction: 'Returned for correction',
  withdrawn: 'Withdrawn',
}

export const NOMINATION_STATUS_TONES: Record<NominationStatus, string> = {
  draft: 'bg-cream-100 text-ink-600 ring-cream-300',
  submitted: 'bg-sky-50 text-sky-700 ring-sky-200',
  under_review: 'bg-amber-50 text-amber-700 ring-amber-200',
  recommended: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  approved: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  rejected: 'bg-red-50 text-red-700 ring-red-200',
  returned_for_correction: 'bg-orange-50 text-orange-700 ring-orange-200',
  withdrawn: 'bg-ink-500/10 text-ink-600 ring-ink-500/20',
}

export const NOMINATION_STATUS_ORDER: NominationStatus[] = [
  'submitted',
  'under_review',
  'recommended',
  'approved',
  'rejected',
  'returned_for_correction',
  'withdrawn',
  'draft',
]

export const NOMINATION_ACTION_LABELS: Record<NominationAction, string> = {
  created: 'Nomination created',
  submitted: 'Submitted for review',
  review_started: 'Review started',
  recommended: 'Recommended for approval',
  approved: 'Approved',
  rejected: 'Rejected',
  returned: 'Returned for correction',
  withdrawn: 'Withdrawn',
  override_injected: 'Injected by manual override',
  override_removed: 'Removed by manual override',
}

export const NOMINATION_TRANSITION_LABELS: Partial<
  Record<NominationAction, string>
> = {
  submitted: 'Submit for review',
  review_started: 'Start review',
  recommended: 'Recommend',
  approved: 'Approve',
  rejected: 'Reject',
  returned: 'Return for correction',
  withdrawn: 'Withdraw',
}

export const NOMINATION_ACTION_ENDPOINTS: Partial<
  Record<NominationAction, string>
> = {
  submitted: 'submit',
  review_started: 'review',
  recommended: 'recommend',
  approved: 'approve',
  rejected: 'reject',
  returned: 'return',
  withdrawn: 'withdraw',
}

export const DECISION_COMMENT_MIN_LENGTH = 10
export const OVERRIDE_JUSTIFICATION_MIN_LENGTH = 10

/** Statuses occupied by an active nomination, eligible for manual removal. */
export const REMOVABLE_NOMINATION_STATUSES: NominationStatus[] = [
  'draft',
  'submitted',
  'under_review',
  'recommended',
  'returned_for_correction',
  'approved',
]

export function isRemovableNomination(status: NominationStatus): boolean {
  return REMOVABLE_NOMINATION_STATUSES.includes(status)
}

export interface NominationBoardColumn {
  key: string
  label: string
  statuses: NominationStatus[]
  tone: string
}

export const NOMINATION_BOARD_COLUMNS: NominationBoardColumn[] = [
  {
    key: 'intake',
    label: 'Submitted',
    statuses: ['submitted'],
    tone: 'border-sky-200',
  },
  {
    key: 'under_review',
    label: 'Under review',
    statuses: ['under_review'],
    tone: 'border-amber-200',
  },
  {
    key: 'recommended',
    label: 'Recommended',
    statuses: ['recommended'],
    tone: 'border-indigo-200',
  },
  {
    key: 'approved',
    label: 'Approved',
    statuses: ['approved'],
    tone: 'border-emerald-200',
  },
  {
    key: 'corrections',
    label: 'Returned / drafts',
    statuses: ['returned_for_correction', 'draft'],
    tone: 'border-orange-200',
  },
  {
    key: 'closed',
    label: 'Rejected / withdrawn',
    statuses: ['rejected', 'withdrawn'],
    tone: 'border-cream-300',
  },
]

export function groupNominations(
  items: readonly Nomination[],
): Record<string, Nomination[]> {
  const grouped: Record<string, Nomination[]> = Object.fromEntries(
    NOMINATION_BOARD_COLUMNS.map((column) => [column.key, []]),
  )
  for (const nomination of items) {
    const column = NOMINATION_BOARD_COLUMNS.find((entry) =>
      entry.statuses.includes(nomination.status),
    )
    if (column) {
      grouped[column.key]?.push(nomination)
    }
  }
  return grouped
}

export function nominationQueueCount(summary: NominationSummary): number {
  return summary.submitted + summary.under_review + summary.recommended
}

export function isOpenNomination(status: NominationStatus): boolean {
  return (
    status === 'draft' ||
    status === 'submitted' ||
    status === 'under_review' ||
    status === 'recommended' ||
    status === 'returned_for_correction'
  )
}

export function normalizeComment(value: string): string {
  return value.trim().replace(/\s+/g, ' ')
}

export function validateDecisionComment(
  action: NominationAction,
  comment: string,
): string | null {
  const cleaned = normalizeComment(comment)
  if (action !== 'rejected' && action !== 'returned') {
    return null
  }
  if (!cleaned) {
    return action === 'rejected'
      ? 'Provide a reason for rejecting this nomination.'
      : 'Tell the nominator what must be corrected.'
  }
  if (cleaned.length < DECISION_COMMENT_MIN_LENGTH) {
    return `The comment must be at least ${DECISION_COMMENT_MIN_LENGTH} characters.`
  }
  return null
}

export function validateOverrideJustification(value: string): string | null {
  const cleaned = normalizeComment(value)
  if (!cleaned) {
    return 'Record the command authority reason for this override.'
  }
  if (cleaned.length < OVERRIDE_JUSTIFICATION_MIN_LENGTH) {
    return `The justification must be at least ${OVERRIDE_JUSTIFICATION_MIN_LENGTH} characters.`
  }
  return null
}

export function actionTone(action: NominationAction): string {
  if (action === 'approved') {
    return 'bg-forest-800 text-cream-50 hover:bg-forest-900'
  }
  if (action === 'rejected') {
    return 'bg-red-600 text-white hover:bg-red-700'
  }
  if (action === 'recommended') {
    return 'bg-indigo-600 text-white hover:bg-indigo-700'
  }
  return 'border border-cream-300 bg-white text-forest-900 hover:border-gold-400'
}

function buildQuery(query: NominationQuery): string {
  const params = new URLSearchParams()
  if (query.status) {
    params.set('status', query.status)
  }
  if (query.course_id) {
    params.set('course_id', query.course_id)
  }
  if (query.q?.trim()) {
    params.set('q', query.q.trim())
  }
  if (query.page !== undefined) {
    params.set('page', String(query.page))
  }
  if (query.page_size !== undefined) {
    params.set('page_size', String(query.page_size))
  }
  const serialized = params.toString()
  return serialized ? `?${serialized}` : ''
}

export { buildQuery as buildNominationQuery }

export interface EligibleOfficerQuery {
  q?: string
  page?: number
  page_size?: number
}

export const nominationsApi = {
  list(
    query: NominationQuery = {},
    signal?: AbortSignal,
  ): Promise<NominationListResponse> {
    return apiRequest<NominationListResponse>(
      `/nominations${buildQuery(query)}`,
      { signal },
    )
  },
  get(nominationId: string, signal?: AbortSignal): Promise<NominationDetail> {
    return apiRequest<NominationDetail>(`/nominations/${nominationId}`, {
      signal,
    })
  },
  eligibleOfficers(
    courseId: string,
    query: EligibleOfficerQuery = {},
    signal?: AbortSignal,
  ): Promise<EligibleOfficerListResponse> {
    const params = new URLSearchParams({ course_id: courseId })
    if (query.q?.trim()) {
      params.set('q', query.q.trim())
    }
    if (query.page !== undefined) {
      params.set('page', String(query.page))
    }
    if (query.page_size !== undefined) {
      params.set('page_size', String(query.page_size))
    }
    return apiRequest<EligibleOfficerListResponse>(
      `/nominations/eligible-officers?${params.toString()}`,
      { signal },
    )
  },
  refreshEligibleOfficers(
    courseId: string,
    signal?: AbortSignal,
  ): Promise<CourseEligibilityResults> {
    const params = new URLSearchParams({ course_id: courseId })
    return apiRequest<CourseEligibilityResults>(
      `/nominations/eligible-officers/refresh?${params.toString()}`,
      { method: 'POST', signal },
    )
  },
  create(payload: NominationCreateInput): Promise<NominationDetail> {
    return apiRequest<NominationDetail>('/nominations', {
      method: 'POST',
      body: payload,
    })
  },
  injectOverride(
    payload: NominationOverrideInjectInput,
  ): Promise<NominationDetail> {
    return apiRequest<NominationDetail>('/nominations/overrides/inject', {
      method: 'POST',
      body: payload,
    })
  },
  removeOverride(
    payload: NominationOverrideRemoveInput,
  ): Promise<NominationDetail> {
    return apiRequest<NominationDetail>('/nominations/overrides/remove', {
      method: 'POST',
      body: payload,
    })
  },
  transition(
    nominationId: string,
    action: NominationAction,
    comment = '',
  ): Promise<NominationDetail> {
    const endpoint = NOMINATION_ACTION_ENDPOINTS[action]
    if (!endpoint) {
      return Promise.reject(
        new Error(`The ${action} action is not a workflow transition.`),
      )
    }
    return apiRequest<NominationDetail>(
      `/nominations/${nominationId}/${endpoint}`,
      { method: 'POST', body: { comment: normalizeComment(comment) } },
    )
  },
}
