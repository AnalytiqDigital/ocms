import type { OfficerSummary } from '@/types/personnel'

export interface GapCourseRef {
  id: string
  code: string
  title: string
}

export interface CareerGapRow {
  officer: OfficerSummary
  rule_id: string
  course: GapCourseRef
  max_time_in_rank_months: number
  months_in_rank: number
  months_overdue: number
  cohort_label: string
}

export interface RankGapSummary {
  rank_id: string
  rank_title: string
  officers: number
  gaps: number
}

export interface CourseGapSummary {
  course_id: string
  course_code: string
  course_title: string
  officers: number
  gaps: number
}

export interface CohortGapSummary {
  rank_id: string
  rank_title: string
  intake_number: string
  officers: number
  gaps: number
}

export interface GapAnalysisResponse {
  items: CareerGapRow[]
  total: number
  overdue_officers: number
  page: number
  page_size: number
  pages: number
  by_rank: RankGapSummary[]
  by_course: CourseGapSummary[]
  cohorts: CohortGapSummary[]
  generated_at: string
}

export interface GapAnalysisQuery {
  rank_id?: string
  course_id?: string
  corps_id?: string
  intake_number?: string
  q?: string
  min_months_overdue?: number
  page?: number
  page_size?: number
}

export interface CareerRule {
  id: string
  rank_id: string
  course_id: string
  max_time_in_rank_months: number
  title: string
  rationale: string
  is_active: boolean
  rank_title: string
  rank_code: string
  course_code: string
  course_title: string
}

export interface CareerRuleInput {
  rank_id: string
  course_id: string
  max_time_in_rank_months: number
  title: string
  rationale: string
  is_active: boolean
}

export interface CareerRuleListResponse {
  items: CareerRule[]
  total: number
}

export interface GapCourseOption {
  id: string
  code: string
  title: string
  status: string
  start_date: string | null
  nomination_open_date: string | null
  nomination_close_date: string | null
  slots: number | null
  nomination_open: boolean
}

export interface GapCourseListResponse {
  items: GapCourseOption[]
  total: number
}

export type GapCourseScope = 'nomination' | 'catalogue'

export interface BulkNominationInput {
  course_id: string
  officer_ids: string[]
  justification: string
  submit: boolean
}

export interface BulkNominationResultItem {
  officer_id: string
  service_number: string
  full_name: string
  nominated: boolean
  nomination_id: string | null
  reason: string | null
}

export interface BulkNominationResponse {
  course: GapCourseRef
  requested: number
  nominated: number
  failed: number
  submitted: boolean
  results: BulkNominationResultItem[]
}
