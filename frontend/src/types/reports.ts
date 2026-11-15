import type { CourseStatus } from '@/types/courses'

export interface OfficerRankRow {
  rank_id: string
  rank: string
  abbreviation: string
  precedence: number
  officer_count: number
}

export interface OfficerCorpsRow {
  corps_id: string
  corps: string
  code: string
  officer_count: number
}

export interface CourseCompletionRow {
  course_id: string
  code: string
  title: string
  status: CourseStatus
  start_date: string | null
  end_date: string | null
  roster_count: number
  completed_count: number
  incomplete_count: number
  withdrawn_count: number
  completion_rate: number
}

export interface RankReport {
  generated_at: string
  items: OfficerRankRow[]
  total_officers: number
}

export interface CorpsReport {
  generated_at: string
  items: OfficerCorpsRow[]
  total_officers: number
}

export interface ReportsSummary {
  generated_at: string
  active_officers: number
  courses: number
  roster_count: number
  completed_count: number
  completion_rate: number
}

export interface CompletionReport {
  generated_at: string
  summary: ReportsSummary
  items: CourseCompletionRow[]
}
