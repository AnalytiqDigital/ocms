import type { Corps, OfficerType, Rank } from '@/types/personnel'

export type CourseStatus =
  | 'draft'
  | 'published'
  | 'upcoming'
  | 'open_for_nomination'
  | 'nomination_closed'
  | 'awaiting_attendance'
  | 'on_course'
  | 'completed'
  | 'deferred'
  | 'cancelled'
  | 'archived'

export type MaterialType = 'syllabus' | 'manual' | 'reading' | 'form' | 'link'

export interface CourseCategory {
  id: string
  code: string
  name: string
  description: string
  is_active: boolean
}

export interface CourseBrief {
  id: string
  code: string
  title: string
  status: CourseStatus
}

export interface CoursePrerequisiteRead {
  id: string
  prerequisite_course: CourseBrief | null
  requirement: string
  is_mandatory: boolean
  notes: string
}

export interface CourseEligibilityRead {
  eligible_ranks: Rank[]
  eligible_corps: Corps[]
  eligible_officer_types: OfficerType[]
  min_time_in_rank_months: number
  min_years_of_service: number
  additional_requirements: string
  prerequisites: CoursePrerequisiteRead[]
}

export interface CourseFinancialRead {
  fee_amount: string
  allowance_amount: string
  currency: string
  funding_source: string
  budget_code: string | null
  remarks: string
}

export interface CourseMaterialRead {
  id: string
  title: string
  material_type: MaterialType
  reference: string | null
  description: string
  is_required: boolean
  display_order: number
}

export interface CourseSummary {
  id: string
  code: string
  legacy_number: number | null
  title: string
  category: CourseCategory
  organising_body: string
  status: CourseStatus
  nomination_open_date: string | null
  nomination_close_date: string | null
  start_date: string | null
  end_date: string | null
  slots: number | null
  financial: CourseFinancialRead | null
  eligibility: CourseEligibilityRead | null
  eligibility_complete: boolean
  eligibility_gaps: string[]
  allowed_transitions: CourseStatus[]
}

export interface CourseDetail extends CourseSummary {
  description: string
  materials: CourseMaterialRead[]
  created_at: string
  updated_at: string
  published_at: string | null
  archived_at: string | null
}

export interface CourseListResponse {
  items: CourseSummary[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface CourseReference {
  categories: CourseCategory[]
  statuses: CourseStatus[]
  ranks: Rank[]
  corps: Corps[]
  officer_types: OfficerType[]
  prerequisite_courses: CourseBrief[]
}

export interface CourseQuery {
  q?: string
  status?: CourseStatus
  category_id?: string
  page?: number
  page_size?: number
}

export interface CoursePrerequisiteInput {
  prerequisite_course_id?: string | null
  requirement?: string
  is_mandatory?: boolean
  notes?: string
}

export interface CourseEligibilityInput {
  eligible_rank_ids: string[]
  eligible_corps_ids: string[]
  eligible_officer_type_ids?: string[]
  min_time_in_rank_months: number
  min_years_of_service: number
  additional_requirements: string
  prerequisites: CoursePrerequisiteInput[]
}

export interface CourseFinancialInput {
  fee_amount: string
  allowance_amount: string
  currency: string
  funding_source: string
  budget_code?: string | null
  remarks?: string
}

export interface CourseMaterialInput {
  title: string
  material_type?: MaterialType
  reference?: string | null
  description?: string
  is_required?: boolean
  display_order?: number
}

export interface CourseCreateInput {
  code: string
  legacy_number?: number | null
  title: string
  category_id: string
  organising_body: string
  description?: string
  nomination_open_date?: string | null
  nomination_close_date?: string | null
  start_date?: string | null
  end_date?: string | null
  slots: number
  eligibility: CourseEligibilityInput
  financial: CourseFinancialInput
  materials?: CourseMaterialInput[]
}

export interface CourseUpdateInput {
  code?: string
  legacy_number?: number | null
  title?: string
  category_id?: string
  organising_body?: string
  description?: string
  nomination_open_date?: string | null
  nomination_close_date?: string | null
  start_date?: string | null
  end_date?: string | null
  slots?: number
  eligibility?: CourseEligibilityInput
  financial?: CourseFinancialInput
  materials?: CourseMaterialInput[]
}

export interface CourseCategoryInput {
  code: string
  name: string
  description?: string
}

export interface OfficerTypeInput {
  code: string
  name: string
  description?: string
}
