import { apiRequest } from '@/lib/api'
import type {
  BulkNominationInput,
  BulkNominationResponse,
  CareerRuleInput,
  CareerRuleListResponse,
  GapAnalysisQuery,
  GapAnalysisResponse,
  GapCourseListResponse,
  GapCourseScope,
} from '@/types/gaps'

/** Mirrors the backend batch cap so the picker never submits a doomed request. */
export const MAX_BULK_OFFICERS = 100
export const MIN_BULK_JUSTIFICATION = 10
export const MAX_BULK_JUSTIFICATION = 2000
export const DEFAULT_MIN_MONTHS_OVERDUE = 0

export function buildGapQuery(query: GapAnalysisQuery): string {
  const params = new URLSearchParams()
  if (query.rank_id) {
    params.set('rank_id', query.rank_id)
  }
  if (query.course_id) {
    params.set('course_id', query.course_id)
  }
  if (query.corps_id) {
    params.set('corps_id', query.corps_id)
  }
  if (query.intake_number?.trim()) {
    params.set('intake_number', query.intake_number.trim())
  }
  if (query.q?.trim()) {
    params.set('q', query.q.trim())
  }
  if (
    query.min_months_overdue !== undefined &&
    query.min_months_overdue !== DEFAULT_MIN_MONTHS_OVERDUE
  ) {
    params.set('min_months_overdue', String(query.min_months_overdue))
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

export function normalizeJustification(value: string): string {
  return value.trim().replace(/\s+/g, ' ')
}

export function validateBulkJustification(value: string): string | null {
  const cleaned = normalizeJustification(value)
  if (!cleaned) {
    return 'State why these officers are being added to the nomination pool.'
  }
  if (cleaned.length < MIN_BULK_JUSTIFICATION) {
    return `The justification must be at least ${MIN_BULK_JUSTIFICATION} characters.`
  }
  if (cleaned.length > MAX_BULK_JUSTIFICATION) {
    return `The justification must not exceed ${MAX_BULK_JUSTIFICATION} characters.`
  }
  return null
}

export interface BulkSelectionCheck {
  officerIds: string[]
  error: string | null
}

/**
 * De-duplicates the selection and enforces the backend caps before a request
 * is attempted, so the officer sees the limit instead of a 422 response.
 */
export function prepareBulkSelection(selected: readonly string[]): BulkSelectionCheck {
  const officerIds = Array.from(new Set(selected))
  if (officerIds.length === 0) {
    return { officerIds, error: 'Select at least one overdue officer.' }
  }
  if (officerIds.length > MAX_BULK_OFFICERS) {
    return {
      officerIds,
      error: `Select at most ${MAX_BULK_OFFICERS} officers per bulk nomination.`,
    }
  }
  return { officerIds, error: null }
}

export const gapsApi = {
  analysis(
    query: GapAnalysisQuery,
    signal?: AbortSignal,
  ): Promise<GapAnalysisResponse> {
    return apiRequest<GapAnalysisResponse>(
      `/gaps/analysis${buildGapQuery(query)}`,
      { signal },
    )
  },
  rules(signal?: AbortSignal): Promise<CareerRuleListResponse> {
    return apiRequest<CareerRuleListResponse>('/gaps/rules', { signal })
  },
  replaceRules(rules: CareerRuleInput[]): Promise<CareerRuleListResponse> {
    return apiRequest<CareerRuleListResponse>('/gaps/rules', {
      method: 'PUT',
      body: { rules },
    })
  },
  courses(
    scope: GapCourseScope = 'nomination',
    signal?: AbortSignal,
  ): Promise<GapCourseListResponse> {
    return apiRequest<GapCourseListResponse>(`/gaps/courses?scope=${scope}`, {
      signal,
    })
  },
  nominate(payload: BulkNominationInput): Promise<BulkNominationResponse> {
    return apiRequest<BulkNominationResponse>('/gaps/nominate', {
      method: 'POST',
      body: payload,
    })
  },
}
