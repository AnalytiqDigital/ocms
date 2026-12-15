import type { CourseBrief } from '@/types/courses'
import type {
  CourseEligibilityEvaluation,
  EligibilityCategory,
} from '@/types/eligibility'
import type { OfficerSummary } from '@/types/personnel'

export type NominationStatus =
  | 'draft'
  | 'submitted'
  | 'under_review'
  | 'recommended'
  | 'approved'
  | 'rejected'
  | 'returned_for_correction'
  | 'withdrawn'

export type NominationAction =
  | 'created'
  | 'submitted'
  | 'review_started'
  | 'recommended'
  | 'approved'
  | 'rejected'
  | 'returned'
  | 'withdrawn'
  | 'override_injected'
  | 'override_removed'

export type AssignmentStatus = 'assigned' | 'completed' | 'cancelled'

export interface NominationHistoryEntry {
  id: string
  action: NominationAction
  from_status: NominationStatus | null
  to_status: NominationStatus
  actor: string
  actor_role: string
  comment: string
  created_at: string
}

export interface Nomination {
  id: string
  course: CourseBrief
  officer: OfficerSummary
  status: NominationStatus
  justification: string
  decision_comment: string | null
  eligibility_category: EligibilityCategory
  eligibility_reason: string
  nominated_by: string | null
  approved_by: string | null
  submitted_at: string | null
  review_started_at: string | null
  decided_at: string | null
  withdrawn_at: string | null
  created_at: string
  updated_at: string
  available_actions: NominationAction[]
  assignment_id: string | null
}

export interface NominationDetail extends Nomination {
  history: NominationHistoryEntry[]
}

export interface NominationSummary {
  total: number
  draft: number
  submitted: number
  under_review: number
  recommended: number
  approved: number
  rejected: number
  returned_for_correction: number
  withdrawn: number
}

export interface NominationListResponse {
  items: Nomination[]
  summary: NominationSummary
  total: number
  page: number
  page_size: number
  pages: number
}

export interface EligibleOfficerListResponse {
  course: CourseBrief
  nomination_open: boolean
  items: CourseEligibilityEvaluation[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface NominationCreateInput {
  course_id: string
  officer_id: string
  justification: string
  submit: boolean
}

export interface NominationOverrideInjectInput {
  course_id: string
  officer_id: string
  justification: string
  approve: boolean
}

export interface NominationOverrideRemoveInput {
  course_id: string
  officer_id: string
  justification: string
}

export interface NominationQuery {
  status?: NominationStatus
  course_id?: string
  q?: string
  page?: number
  page_size?: number
}

export interface Assignment {
  id: string
  course: CourseBrief
  officer: OfficerSummary
  status: AssignmentStatus
  assigned_at: string
  assigned_by: string | null
  nomination_id: string | null
  remarks: string
}

export interface AssignmentSummary {
  total: number
  assigned: number
  completed: number
  cancelled: number
}

export interface AssignmentCourseOverview {
  course: CourseBrief
  summary: AssignmentSummary
}

export interface AssignmentListResponse {
  course: CourseBrief | null
  summary: AssignmentSummary
  items: Assignment[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface AssignmentQuery {
  course_id?: string
  status?: AssignmentStatus
  q?: string
  page?: number
  page_size?: number
}
