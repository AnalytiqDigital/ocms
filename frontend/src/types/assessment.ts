import type { CourseBrief } from '@/types/courses'
import type { OfficerSummary } from '@/types/personnel'

export type AttendanceStatus = 'pending' | 'present' | 'absent' | 'excused'

export type CompletionStatus =
  | 'in_progress'
  | 'completed'
  | 'incomplete'
  | 'withdrawn'

export type FeedbackRequestStatus = 'pending' | 'submitted' | 'revoked'

export type FeedbackResponseStatus = 'submitted' | 'under_review' | 'published'

export type FeedbackQuestionType = 'rating' | 'text' | 'choice'

export type FeedbackPublicationAction =
  | 'review_started'
  | 'remarks_updated'
  | 'answers_edited'
  | 'published'

export type CourseGradeValue =
  | 'distinction'
  | 'merit'
  | 'pass'
  | 'fail'
  | 'incomplete'

export interface FeedbackLink {
  request_id: string
  status: FeedbackRequestStatus
  expires_at: string
  used_at: string | null
  url: string | null
}

export interface AttendanceRecord {
  id: string
  assignment_id: string
  course: CourseBrief
  officer: OfficerSummary
  attendance_status: AttendanceStatus
  completion_status: CompletionStatus
  completed_at: string | null
  recorded_by: string | null
  recorded_at: string | null
  remarks: string
  feedback: FeedbackLink | null
}

export interface AttendanceSummary {
  total: number
  pending: number
  present: number
  absent: number
  excused: number
  in_progress: number
  completed: number
  incomplete: number
  withdrawn: number
  feedback_pending: number
  feedback_submitted: number
}

export interface AttendanceCourseOverview {
  course: CourseBrief
  summary: AttendanceSummary
}

export interface AttendanceListResponse {
  course: CourseBrief | null
  summary: AttendanceSummary
  items: AttendanceRecord[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface AttendanceQuery {
  course_id?: string
  attendance_status?: AttendanceStatus
  completion_status?: CompletionStatus
  q?: string
  page?: number
  page_size?: number
}

export interface AttendanceUpdateInput {
  attendance_status?: AttendanceStatus
  completion_status?: CompletionStatus
  remarks?: string
}

export interface CourseNominationHistory {
  id: string
  course: CourseBrief
  status: string
  justification: string
  decision_comment: string | null
  submitted_at: string | null
  decided_at: string | null
  withdrawn_at: string | null
  created_at: string
  updated_at: string
  assignment_id: string | null
}

export interface CourseAttendanceHistory {
  id: string
  assignment_id: string
  assignment_status: string
  course: CourseBrief
  attendance_status: AttendanceStatus
  completion_status: CompletionStatus
  completed_at: string | null
  recorded_at: string | null
  remarks: string
  grade: CourseGradeValue | null
}

export interface OfficerCourseRecordHistory {
  id: string
  course: CourseBrief
  source: 'onboarding' | 'attendance' | 'legacy_certificate' | 'manual' | 'imported'
  source_attendance_id: string | null
  status: 'completed' | 'in_progress' | 'failed' | 'withdrawn'
  completion_date: string | null
  grade: string | null
  remarks: string
}

export interface OfficerCourseHistory {
  nominations: CourseNominationHistory[] | null
  attendance: CourseAttendanceHistory[] | null
  records: OfficerCourseRecordHistory[]
}

export interface FeedbackQuestion {
  id: string
  prompt: string
  type: FeedbackQuestionType
  required: boolean
  scale_min: number
  scale_max: number
  options: string[]
}

export interface FeedbackTemplate {
  id: string
  course: CourseBrief
  version: number
  title: string
  instructions: string
  questions: FeedbackQuestion[]
  status: 'draft' | 'active' | 'archived'
  published_at: string | null
  created_by: string | null
  created_at: string
}

export interface FeedbackTemplateCreateInput {
  course_id: string
  title: string
  instructions?: string
  questions: FeedbackQuestion[]
}

export interface OfficerFeedbackForm {
  course_code: string
  course_title: string
  officer_name: string
  template_title: string
  instructions: string
  questions: FeedbackQuestion[]
  expires_at: string
}

export interface OfficerFeedbackTask {
  request_id: string
  course: CourseBrief
  template_title: string
  status: FeedbackRequestStatus
  expires_at: string
  submitted_at: string | null
  expired: boolean
}

export interface FeedbackAnswerInput {
  question_id: string
  rating?: number
  text?: string
  choice?: string
}

export interface FeedbackSubmissionReceipt {
  message: string
  submitted_at: string
}

export interface FeedbackAnswer {
  question_id: string
  prompt: string
  type: FeedbackQuestionType
  value: string | number | null
  required: boolean
  scale_min: number
  scale_max: number
  options: string[]
}

export interface FeedbackPublication {
  id: string
  action: FeedbackPublicationAction
  actor: string
  actor_role: string
  comment: string
  created_at: string
}

export interface FeedbackResponse {
  id: string
  course: CourseBrief
  officer: OfficerSummary
  status: FeedbackResponseStatus
  template_title: string
  submitted_at: string
  reviewed_by: string | null
  reviewed_at: string | null
  published_by: string | null
  published_at: string | null
  internal_remarks: string
}

export interface FeedbackResponseDetail extends FeedbackResponse {
  answers: FeedbackAnswer[]
  history: FeedbackPublication[]
}

export interface FeedbackSummary {
  total: number
  submitted: number
  under_review: number
  published: number
}

export interface FeedbackListResponse {
  items: FeedbackResponse[]
  summary: FeedbackSummary
  total: number
  page: number
  page_size: number
  pages: number
}

export interface FeedbackQuery {
  status?: FeedbackResponseStatus
  course_id?: string
  q?: string
  page?: number
  page_size?: number
}

export interface CourseGrade {
  id: string
  assignment_id: string
  course: CourseBrief
  officer: OfficerSummary
  grade: CourseGradeValue
  score: string | null
  remarks: string
  verified_by: string | null
  verified_at: string
  updated_at: string
}

export interface GradeSummary {
  total: number
  distinction: number
  merit: number
  pass: number
  fail: number
  incomplete: number
}

export interface CourseGradeListResponse {
  items: CourseGrade[]
  summary: GradeSummary
  total: number
  page: number
  page_size: number
  pages: number
}

export interface CourseGradeQuery {
  course_id?: string
  officer_id?: string
  grade?: CourseGradeValue
  q?: string
  page?: number
  page_size?: number
}

export interface CourseGradeInput {
  grade: CourseGradeValue
  score?: string | number | null
  remarks?: string
}
