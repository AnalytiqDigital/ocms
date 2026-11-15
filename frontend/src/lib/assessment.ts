import { apiRequest } from '@/lib/api'
import type {
  AttendanceCourseOverview,
  AttendanceListResponse,
  AttendanceQuery,
  AttendanceRecord,
  AttendanceStatus,
  AttendanceUpdateInput,
  CompletionStatus,
  CourseGrade,
  CourseGradeInput,
  CourseGradeListResponse,
  CourseGradeQuery,
  CourseGradeValue,
  FeedbackListResponse,
  FeedbackQuery,
  FeedbackRequestStatus,
  FeedbackResponseDetail,
  FeedbackResponseStatus,
  FeedbackTemplate,
  FeedbackTemplateCreateInput,
  PublicFeedbackAnswer,
  PublicFeedbackForm,
  PublicFeedbackReceipt,
  FeedbackLink,
} from '@/types/assessment'

export const ATTENDANCE_STATUS_LABELS: Record<AttendanceStatus, string> = {
  pending: 'Pending',
  present: 'Present',
  absent: 'Absent',
  excused: 'Excused',
}

export const ATTENDANCE_STATUS_TONES: Record<AttendanceStatus, string> = {
  pending: 'bg-cream-100 text-ink-600 ring-cream-300',
  present: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  absent: 'bg-red-50 text-red-700 ring-red-200',
  excused: 'bg-sky-50 text-sky-700 ring-sky-200',
}

export const COMPLETION_STATUS_LABELS: Record<CompletionStatus, string> = {
  in_progress: 'In progress',
  completed: 'Completed',
  incomplete: 'Incomplete',
  withdrawn: 'Withdrawn',
}

export const COMPLETION_STATUS_TONES: Record<CompletionStatus, string> = {
  in_progress: 'bg-cream-100 text-ink-600 ring-cream-300',
  completed: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  incomplete: 'bg-amber-50 text-amber-700 ring-amber-200',
  withdrawn: 'bg-red-50 text-red-700 ring-red-200',
}

export const FEEDBACK_REQUEST_LABELS: Record<FeedbackRequestStatus, string> = {
  pending: 'Link open',
  submitted: 'Submitted',
  revoked: 'Revoked',
}

export const FEEDBACK_REQUEST_TONES: Record<FeedbackRequestStatus, string> = {
  pending: 'bg-sky-50 text-sky-700 ring-sky-200',
  submitted: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  revoked: 'bg-red-50 text-red-700 ring-red-200',
}

export const FEEDBACK_STATUS_LABELS: Record<FeedbackResponseStatus, string> = {
  submitted: 'Awaiting review',
  under_review: 'Under review',
  published: 'Published',
}

export const FEEDBACK_STATUS_TONES: Record<FeedbackResponseStatus, string> = {
  submitted: 'bg-amber-50 text-amber-700 ring-amber-200',
  under_review: 'bg-sky-50 text-sky-700 ring-sky-200',
  published: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
}

export const FEEDBACK_ACTION_LABELS = {
  review_started: 'Review started',
  remarks_updated: 'Internal remarks updated',
  published: 'Published',
} as const

export const GRADE_LABELS: Record<CourseGradeValue, string> = {
  distinction: 'Distinction',
  merit: 'Merit',
  pass: 'Pass',
  fail: 'Fail',
  incomplete: 'Incomplete',
}

export const GRADE_TONES: Record<CourseGradeValue, string> = {
  distinction: 'bg-gold-200/60 text-gold-600 ring-gold-300',
  merit: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  pass: 'bg-sky-50 text-sky-700 ring-sky-200',
  fail: 'bg-red-50 text-red-700 ring-red-200',
  incomplete: 'bg-amber-50 text-amber-700 ring-amber-200',
}

function serialise(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined) continue
    const text = typeof value === 'string' ? value.trim() : String(value)
    if (!text) continue
    search.set(key, text)
  }
  const query = search.toString()
  return query ? `?${query}` : ''
}

export function buildAttendanceQuery(query: AttendanceQuery): string {
  return serialise({
    course_id: query.course_id,
    attendance_status: query.attendance_status,
    completion_status: query.completion_status,
    q: query.q,
    page: query.page,
    page_size: query.page_size,
  })
}

export function buildFeedbackQuery(query: FeedbackQuery): string {
  return serialise({
    status: query.status,
    course_id: query.course_id,
    q: query.q,
    page: query.page,
    page_size: query.page_size,
  })
}

export function buildGradeQuery(query: CourseGradeQuery): string {
  return serialise({
    course_id: query.course_id,
    officer_id: query.officer_id,
    grade: query.grade,
    q: query.q,
    page: query.page,
    page_size: query.page_size,
  })
}

export function isFeedbackLinkLive(link: FeedbackLink | null): boolean {
  return link !== null && link.status === 'pending' && link.url !== null
}

export function formatGradeScore(score: string | null): string {
  return score === null || score === '' ? 'No score' : `${score}%`
}

export function formatAnswerValue(value: string | number | null): string {
  if (value === null || value === '') {
    return 'No response'
  }
  return String(value)
}

export function normaliseRemarks(value: string): string {
  return value.trim().replace(/\s+/g, ' ')
}

export function gradeIsRecordable(status: CompletionStatus): boolean {
  return status === 'completed' || status === 'incomplete'
}

export const attendanceApi = {
  courses(signal?: AbortSignal): Promise<AttendanceCourseOverview[]> {
    return apiRequest<AttendanceCourseOverview[]>('/attendance/courses', {
      signal,
    })
  },
  list(
    query: AttendanceQuery = {},
    signal?: AbortSignal,
  ): Promise<AttendanceListResponse> {
    return apiRequest<AttendanceListResponse>(
      `/attendance${buildAttendanceQuery(query)}`,
      { signal },
    )
  },
  get(id: string, signal?: AbortSignal): Promise<AttendanceRecord> {
    return apiRequest<AttendanceRecord>(`/attendance/${id}`, { signal })
  },
  update(id: string, body: AttendanceUpdateInput): Promise<AttendanceRecord> {
    return apiRequest<AttendanceRecord>(`/attendance/${id}`, {
      method: 'PATCH',
      body,
    })
  },
  reissueLink(id: string): Promise<FeedbackLink> {
    return apiRequest<FeedbackLink>(`/attendance/${id}/feedback-link`, {
      method: 'POST',
    })
  },
}

export const feedbackApi = {
  list(
    query: FeedbackQuery = {},
    signal?: AbortSignal,
  ): Promise<FeedbackListResponse> {
    return apiRequest<FeedbackListResponse>(
      `/feedback${buildFeedbackQuery(query)}`,
      { signal },
    )
  },
  get(id: string, signal?: AbortSignal): Promise<FeedbackResponseDetail> {
    return apiRequest<FeedbackResponseDetail>(`/feedback/${id}`, { signal })
  },
  review(id: string, comment = ''): Promise<FeedbackResponseDetail> {
    return apiRequest<FeedbackResponseDetail>(`/feedback/${id}/review`, {
      method: 'POST',
      body: { comment },
    })
  },
  updateRemarks(
    id: string,
    internalRemarks: string,
  ): Promise<FeedbackResponseDetail> {
    return apiRequest<FeedbackResponseDetail>(`/feedback/${id}/remarks`, {
      method: 'PATCH',
      body: { internal_remarks: internalRemarks },
    })
  },
  publish(id: string, comment = ''): Promise<FeedbackResponseDetail> {
    return apiRequest<FeedbackResponseDetail>(`/feedback/${id}/publish`, {
      method: 'POST',
      body: { comment },
    })
  },
  templates(courseId: string, signal?: AbortSignal): Promise<FeedbackTemplate[]> {
    return apiRequest<FeedbackTemplate[]>(
      `/feedback/templates?course_id=${encodeURIComponent(courseId)}`,
      { signal },
    )
  },
  createTemplate(
    body: FeedbackTemplateCreateInput,
  ): Promise<FeedbackTemplate> {
    return apiRequest<FeedbackTemplate>('/feedback/templates', {
      method: 'POST',
      body,
    })
  },
}

export const publicFeedbackApi = {
  get(token: string, signal?: AbortSignal): Promise<PublicFeedbackForm> {
    return apiRequest<PublicFeedbackForm>(`/public/feedback/${token}`, {
      signal,
    })
  },
  submit(
    token: string,
    answers: PublicFeedbackAnswer[],
  ): Promise<PublicFeedbackReceipt> {
    return apiRequest<PublicFeedbackReceipt>(`/public/feedback/${token}`, {
      method: 'POST',
      body: { answers },
    })
  },
}

export const gradesApi = {
  list(
    query: CourseGradeQuery = {},
    signal?: AbortSignal,
  ): Promise<CourseGradeListResponse> {
    return apiRequest<CourseGradeListResponse>(
      `/course-grades${buildGradeQuery(query)}`,
      { signal },
    )
  },
  upsert(assignmentId: string, body: CourseGradeInput): Promise<CourseGrade> {
    return apiRequest<CourseGrade>(`/course-grades/${assignmentId}`, {
      method: 'PUT',
      body,
    })
  },
}
