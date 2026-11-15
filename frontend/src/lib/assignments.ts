import { apiRequest } from '@/lib/api'
import type {
  Assignment,
  AssignmentCourseOverview,
  AssignmentListResponse,
  AssignmentQuery,
  AssignmentStatus,
} from '@/types/workflow'

export const ASSIGNMENT_STATUS_LABELS: Record<AssignmentStatus, string> = {
  assigned: 'Assigned',
  completed: 'Completed',
  cancelled: 'Cancelled',
}

export const ASSIGNMENT_STATUS_TONES: Record<AssignmentStatus, string> = {
  assigned: 'bg-sky-50 text-sky-700 ring-sky-200',
  completed: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  cancelled: 'bg-red-50 text-red-700 ring-red-200',
}

function buildQuery(query: AssignmentQuery): string {
  const params = new URLSearchParams()
  if (query.course_id) {
    params.set('course_id', query.course_id)
  }
  if (query.status) {
    params.set('status', query.status)
  }
  if (query.q?.trim()) {
    params.set('q', query.q.trim())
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

export { buildQuery as buildAssignmentQuery }

export const assignmentApi = {
  courses(signal?: AbortSignal): Promise<AssignmentCourseOverview[]> {
    return apiRequest<AssignmentCourseOverview[]>(
      '/course-assignments/courses',
      { signal },
    )
  },
  list(
    query: AssignmentQuery = {},
    signal?: AbortSignal,
  ): Promise<AssignmentListResponse> {
    return apiRequest<AssignmentListResponse>(
      `/course-assignments${buildQuery(query)}`,
      { signal },
    )
  },
  cancel(assignmentId: string, justification: string): Promise<Assignment> {
    return apiRequest<Assignment>(
      `/course-assignments/${assignmentId}/cancel`,
      { method: 'POST', body: { justification } },
    )
  },
}
