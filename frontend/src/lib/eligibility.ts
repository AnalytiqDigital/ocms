import { apiRequest } from '@/lib/api'
import type {
  CourseEligibilityEvaluation,
  CourseEligibilityResults,
  EligibilityCategory,
  EligibilityCheckStatus,
  EligibilityExceptionInput,
  EligibilityExceptionRecord,
  EligibilityQuery,
} from '@/types/eligibility'

export const ELIGIBILITY_CATEGORY_LABELS: Record<EligibilityCategory, string> = {
  eligible: 'Eligible',
  not_eligible: 'Not eligible',
  pending_verification: 'Pending verification',
  exception_approved: 'Exception approved',
}

export const ELIGIBILITY_CATEGORY_TONES: Record<EligibilityCategory, string> = {
  eligible: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  not_eligible: 'bg-red-50 text-red-700 ring-red-200',
  pending_verification: 'bg-amber-50 text-amber-700 ring-amber-200',
  exception_approved: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
}

export const ELIGIBILITY_CATEGORY_ORDER: EligibilityCategory[] = [
  'exception_approved',
  'eligible',
  'pending_verification',
  'not_eligible',
]

export const ELIGIBILITY_CHECK_LABELS: Record<EligibilityCheckStatus, string> = {
  pass: 'Passed',
  fail: 'Failed',
  pending: 'Needs verification',
  info: 'For information',
}

export const ELIGIBILITY_CHECK_TONES: Record<EligibilityCheckStatus, string> = {
  pass: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  fail: 'bg-red-50 text-red-700 ring-red-200',
  pending: 'bg-amber-50 text-amber-700 ring-amber-200',
  info: 'bg-cream-100 text-ink-600 ring-cream-300',
}

export const EXCEPTION_REASON_MIN_LENGTH = 10
export const EXCEPTION_REASON_MAX_LENGTH = 1000

export function normalizeExceptionReason(value: string): string {
  return value.trim().replace(/\s+/g, ' ')
}

export function validateExceptionReason(value: string): string | null {
  const cleaned = normalizeExceptionReason(value)
  if (!cleaned) {
    return 'Enter the justification for approving this exception.'
  }
  if (cleaned.length < EXCEPTION_REASON_MIN_LENGTH) {
    return `The audit reason must be at least ${EXCEPTION_REASON_MIN_LENGTH} characters.`
  }
  if (cleaned.length > EXCEPTION_REASON_MAX_LENGTH) {
    return `The audit reason must not exceed ${EXCEPTION_REASON_MAX_LENGTH} characters.`
  }
  return null
}

export function isExceptionCandidate(category: EligibilityCategory): boolean {
  return category === 'not_eligible' || category === 'pending_verification'
}

function buildQuery(query: EligibilityQuery): string {
  const params = new URLSearchParams()
  if (query.category) {
    params.set('category', query.category)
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

export const eligibilityApi = {
  run(courseId: string): Promise<CourseEligibilityResults> {
    return apiRequest<CourseEligibilityResults>(
      `/courses/${courseId}/eligibility/run`,
      { method: 'POST' },
    )
  },
  results(
    courseId: string,
    query: EligibilityQuery = {},
    signal?: AbortSignal,
  ): Promise<CourseEligibilityResults> {
    return apiRequest<CourseEligibilityResults>(
      `/courses/${courseId}/eligibility/results${buildQuery(query)}`,
      { signal },
    )
  },
  approveException(
    courseId: string,
    payload: EligibilityExceptionInput,
  ): Promise<CourseEligibilityEvaluation> {
    return apiRequest<CourseEligibilityEvaluation>(
      `/courses/${courseId}/eligibility/exceptions`,
      { method: 'POST', body: payload },
    )
  },
  listExceptions(
    courseId: string,
    signal?: AbortSignal,
  ): Promise<EligibilityExceptionRecord[]> {
    return apiRequest<EligibilityExceptionRecord[]>(
      `/courses/${courseId}/eligibility/exceptions`,
      { signal },
    )
  },
}
