export interface Rank {
  id: string
  code: string
  title: string
  abbreviation: string
  category: 'commissioned' | 'non_commissioned'
  precedence: number
}

export interface Corps {
  id: string
  code: string
  name: string
  description: string
}

export interface Department {
  id: string
  code: string
  name: string
  description: string
}

export interface Unit {
  id: string
  code: string
  name: string
  unit_type: string
  location: string
  parent_unit_id: string | null
}

export interface OfficerType {
  id: string
  code: string
  name: string
  description: string
  is_active: boolean
}

export interface PersonnelReference {
  ranks: Rank[]
  corps: Corps[]
  departments: Department[]
  units: Unit[]
  officer_types: OfficerType[]
}

export interface Qualification {
  id: string
  qualification: string
  field_of_study: string | null
  institution: string
  year_obtained: number | null
  grade: string | null
}

export interface RankHistoryEntry {
  id: string
  rank: Rank
  effective_date: string
  reference: string | null
  remarks: string
}

export interface PromotionHistoryEntry {
  id: string
  from_rank: Rank | null
  to_rank: Rank
  effective_date: string
  promotion_type: 'substantive' | 'acting' | 'brevet'
  authority: string | null
  remarks: string
}

export interface PostingHistoryEntry {
  id: string
  unit: Unit
  appointment: string
  start_date: string
  end_date: string | null
  remarks: string
}

export interface OfficerSummary {
  id: string
  service_number: string
  intake_number: string
  full_name: string
  email: string | null
  phone: string | null
  rank: Rank
  corps: Corps
  department: Department | null
  unit: Unit | null
  officer_type: OfficerType | null
  current_appointment: string | null
  date_commissioned: string | null
  is_active: boolean
}

export interface OfficerDetail extends OfficerSummary {
  first_name: string
  middle_name: string | null
  last_name: string
  gender: 'male' | 'female' | null
  date_of_birth: string | null
  state_of_origin: string | null
  nationality: string
  date_of_last_promotion: string | null
  created_at: string
  updated_at: string
  deactivated_at: string | null
  rank_history: RankHistoryEntry[]
  promotion_history: PromotionHistoryEntry[]
  posting_history: PostingHistoryEntry[]
  qualifications: Qualification[]
}

export interface OfficerListResponse {
  items: OfficerSummary[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface OfficerQuery {
  q?: string
  rank_id?: string
  corps_id?: string
  department_id?: string
  unit_id?: string
  is_active?: boolean
  page?: number
  page_size?: number
}

export interface QualificationInput {
  qualification: string
  field_of_study?: string | null
  institution: string
  year_obtained?: number | null
  grade?: string | null
}

export interface PriorCompletedCourseInput {
  course_id: string
  completion_date: string
  grade?: string | null
}

export interface OfficerCreateInput {
  service_number: string
  intake_number: string
  first_name: string
  middle_name?: string | null
  last_name: string
  email?: string | null
  phone?: string | null
  gender?: 'male' | 'female' | null
  date_of_birth?: string | null
  state_of_origin?: string | null
  nationality?: string
  rank_id: string
  corps_id: string
  department_id?: string | null
  unit_id?: string | null
  officer_type_id?: string | null
  current_appointment?: string | null
  date_commissioned?: string | null
  date_of_last_promotion?: string | null
  qualifications?: QualificationInput[]
  prior_completed_courses?: PriorCompletedCourseInput[]
}

export interface OfficerUpdateInput {
  service_number?: string
  intake_number?: string
  first_name?: string
  middle_name?: string | null
  last_name?: string
  email?: string | null
  phone?: string | null
  gender?: 'male' | 'female' | null
  date_of_birth?: string | null
  state_of_origin?: string | null
  nationality?: string
  rank_id?: string
  corps_id?: string
  department_id?: string | null
  unit_id?: string | null
  officer_type_id?: string | null
  current_appointment?: string | null
  date_commissioned?: string | null
  date_of_last_promotion?: string | null
  effective_date?: string
  promotion_type?: 'substantive' | 'acting' | 'brevet'
  promotion_authority?: string | null
}

export interface CsvImportError {
  row: number
  service_number: string | null
  message: string
}

export interface OfficerPromotionInput {
  rank_id: string
  effective_date: string
  promotion_type: 'substantive' | 'acting' | 'brevet'
  authority?: string | null
  remarks?: string
}

export interface PromotionCourseFlag {
  course_id: string
  code: string
  title: string
  status: string
  category:
    | 'eligible'
    | 'not_eligible'
    | 'pending_verification'
    | 'exception_approved'
  reason: string
}

export interface OfficerPromotionResult {
  officer: OfficerDetail
  previous_rank: Rank
  previous_promotion_date: string | null
  previous_time_in_rank_days: number
  effective_date: string
  time_in_rank_days: number
  courses_reassessed: number
  newly_eligible_courses: PromotionCourseFlag[]
}

export interface CsvImportResult {
  total_rows: number
  created: number
  failed: number
  errors: CsvImportError[]
}
