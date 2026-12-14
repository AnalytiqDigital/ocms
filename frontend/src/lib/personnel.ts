import { apiRequest, apiUpload } from '@/lib/api'
import type {
  CsvImportResult,
  OfficerCreateInput,
  OfficerDetail,
  OfficerListResponse,
  OfficerPromotionInput,
  OfficerPromotionResult,
  OfficerQuery,
  OfficerUpdateInput,
  PersonnelReference,
} from '@/types/personnel'
import type { OfficerCourseHistory } from '@/types/assessment'

function buildQuery(query: OfficerQuery): string {
  const params = new URLSearchParams()
  if (query.q?.trim()) {
    params.set('q', query.q.trim())
  }
  if (query.rank_id) {
    params.set('rank_id', query.rank_id)
  }
  if (query.corps_id) {
    params.set('corps_id', query.corps_id)
  }
  if (query.department_id) {
    params.set('department_id', query.department_id)
  }
  if (query.unit_id) {
    params.set('unit_id', query.unit_id)
  }
  if (query.is_active !== undefined) {
    params.set('is_active', String(query.is_active))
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

export const personnelApi = {
  reference(signal?: AbortSignal): Promise<PersonnelReference> {
    return apiRequest<PersonnelReference>('/officers/reference', { signal })
  },
  list(query: OfficerQuery, signal?: AbortSignal): Promise<OfficerListResponse> {
    return apiRequest<OfficerListResponse>(`/officers${buildQuery(query)}`, {
      signal,
    })
  },
  get(officerId: string, signal?: AbortSignal): Promise<OfficerDetail> {
    return apiRequest<OfficerDetail>(`/officers/${officerId}`, { signal })
  },
  courseHistory(
    officerId: string,
    signal?: AbortSignal,
  ): Promise<OfficerCourseHistory> {
    return apiRequest<OfficerCourseHistory>(
      `/officers/${officerId}/course-history`,
      { signal },
    )
  },
  create(payload: OfficerCreateInput): Promise<OfficerDetail> {
    return apiRequest<OfficerDetail>('/officers', {
      method: 'POST',
      body: payload,
    })
  },
  update(
    officerId: string,
    payload: OfficerUpdateInput,
  ): Promise<OfficerDetail> {
    return apiRequest<OfficerDetail>(`/officers/${officerId}`, {
      method: 'PATCH',
      body: payload,
    })
  },
  archive(officerId: string): Promise<void> {
    return apiRequest<void>(`/officers/${officerId}`, { method: 'DELETE' })
  },
  promote(
    officerId: string,
    payload: OfficerPromotionInput,
  ): Promise<OfficerPromotionResult> {
    return apiRequest<OfficerPromotionResult>(
      `/officers/${officerId}/promote`,
      {
        method: 'POST',
        body: payload,
      },
    )
  },
  importCsv(file: File): Promise<CsvImportResult> {
    const formData = new FormData()
    formData.append('file', file)
    return apiUpload<CsvImportResult>('/officers/import', formData)
  },
}

export type CareerEventKind = 'promotion' | 'rank' | 'posting'

export interface CareerEvent {
  id: string
  kind: CareerEventKind
  date: string
  title: string
  description: string
  meta: string | null
}

const CAREER_ORDER: Record<CareerEventKind, number> = {
  rank: 0,
  promotion: 1,
  posting: 2,
}

export function buildCareerTimeline(officer: OfficerDetail): CareerEvent[] {
  const promotionKeys = new Set(
    officer.promotion_history.map(
      (promotion) => `${promotion.effective_date}:${promotion.to_rank.id}`,
    ),
  )

  const events: CareerEvent[] = []

  for (const entry of officer.rank_history) {
    if (promotionKeys.has(`${entry.effective_date}:${entry.rank.id}`)) {
      continue
    }
    const isCommissioning = entry.remarks.toLowerCase().includes('commission')
    events.push({
      id: `rank-${entry.id}`,
      kind: 'rank',
      date: entry.effective_date,
      title: isCommissioning
        ? `Commissioned as ${entry.rank.title}`
        : `Rank recorded: ${entry.rank.title}`,
      description: entry.reference
        ? `Authority: ${entry.reference}`
        : 'Service record rank entry',
      meta: entry.rank.abbreviation,
    })
  }

  for (const promotion of officer.promotion_history) {
    events.push({
      id: `promotion-${promotion.id}`,
      kind: 'promotion',
      date: promotion.effective_date,
      title: `Promoted to ${promotion.to_rank.title}`,
      description: promotion.from_rank
        ? `${promotion.from_rank.title} to ${promotion.to_rank.title}`
        : promotion.to_rank.title,
      meta: promotion.authority
        ? `${promotion.promotion_type} · ${promotion.authority}`
        : promotion.promotion_type,
    })
  }

  for (const posting of officer.posting_history) {
    events.push({
      id: `posting-${posting.id}`,
      kind: 'posting',
      date: posting.start_date,
      title: posting.unit.name,
      description: posting.appointment || 'Posted to unit',
      meta: posting.end_date
        ? `Ended ${posting.end_date}`
        : 'Current posting',
    })
  }

  return events.sort(
    (first, second) =>
      second.date.localeCompare(first.date) ||
      CAREER_ORDER[first.kind] - CAREER_ORDER[second.kind],
  )
}
