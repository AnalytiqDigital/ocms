import type { CourseBrief } from '@/types/courses'
import type { OfficerSummary } from '@/types/personnel'

export type EligibilityCategory =
  | 'eligible'
  | 'not_eligible'
  | 'pending_verification'
  | 'exception_approved'

export type EligibilityCheckStatus = 'pass' | 'fail' | 'pending' | 'info'

export interface EligibilityCheck {
  code: string
  label: string
  status: EligibilityCheckStatus
  detail: string
}

export interface CourseEligibilityEvaluation {
  id: string
  officer: OfficerSummary
  category: EligibilityCategory
  decision_reason: string
  exception_reason: string | null
  exception_approved_by: string | null
  exception_approved_at: string | null
  checks: EligibilityCheck[]
  evaluated_at: string
  evaluated_by: string | null
}

export interface EligibilitySummary {
  total: number
  eligible: number
  not_eligible: number
  pending_verification: number
  exception_approved: number
}

export interface CourseEligibilityResults {
  course: CourseBrief
  summary: EligibilitySummary
  items: CourseEligibilityEvaluation[]
  total: number
  page: number
  page_size: number
  pages: number
  last_evaluated_at: string | null
}

export interface EligibilityQuery {
  category?: EligibilityCategory
  q?: string
  page?: number
  page_size?: number
}

export interface EligibilityExceptionInput {
  officer_id: string
  reason: string
}

export interface EligibilityExceptionRecord {
  id: string
  course_id: string
  officer_id: string
  officer_name: string
  reason: string
  approved_by: string | null
  created_at: string
}
