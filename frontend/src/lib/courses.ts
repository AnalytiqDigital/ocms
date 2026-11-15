import { apiRequest } from '@/lib/api'
import type {
  CourseCategory,
  CourseCategoryInput,
  CourseCreateInput,
  CourseDetail,
  CourseEligibilityInput,
  CourseListResponse,
  CourseQuery,
  CourseReference,
  CourseStatus,
  CourseUpdateInput,
  MaterialType,
  OfficerTypeInput,
} from '@/types/courses'
import type { OfficerType } from '@/types/personnel'

export const COURSE_STATUS_LABELS: Record<CourseStatus, string> = {
  draft: 'Draft',
  published: 'Published',
  upcoming: 'Upcoming',
  open_for_nomination: 'Open for nomination',
  nomination_closed: 'Nomination closed',
  awaiting_attendance: 'Awaiting attendance',
  on_course: 'On course',
  completed: 'Completed',
  deferred: 'Deferred',
  cancelled: 'Cancelled',
  archived: 'Archived',
}

export const COURSE_STATUS_TONES: Record<CourseStatus, string> = {
  draft: 'bg-cream-100 text-ink-600 ring-cream-300',
  published: 'bg-sky-50 text-sky-700 ring-sky-200',
  upcoming: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  open_for_nomination: 'bg-gold-200/40 text-gold-700 ring-gold-300',
  nomination_closed: 'bg-amber-50 text-amber-700 ring-amber-200',
  awaiting_attendance: 'bg-cyan-50 text-cyan-700 ring-cyan-200',
  on_course: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  completed: 'bg-forest-100 text-forest-800 ring-forest-200',
  deferred: 'bg-orange-50 text-orange-700 ring-orange-200',
  cancelled: 'bg-red-50 text-red-700 ring-red-200',
  archived: 'bg-ink-500/10 text-ink-600 ring-ink-500/20',
}

export const MATERIAL_TYPE_LABELS: Record<MaterialType, string> = {
  syllabus: 'Syllabus',
  manual: 'Manual',
  reading: 'Reading',
  form: 'Form',
  link: 'Link',
}

export function formatCourseStatus(status: CourseStatus): string {
  return COURSE_STATUS_LABELS[status]
}

export function formatMoney(amount: string | null, currency = 'NGN'): string {
  if (amount === null) {
    return 'Not recorded'
  }
  const value = Number(amount)
  if (!Number.isFinite(value)) {
    return 'Not recorded'
  }
  return new Intl.NumberFormat('en-NG', {
    style: 'currency',
    currency,
    maximumFractionDigits: 2,
  }).format(value)
}

function buildQuery(query: CourseQuery): string {
  const params = new URLSearchParams()
  if (query.q?.trim()) {
    params.set('q', query.q.trim())
  }
  if (query.status) {
    params.set('status', query.status)
  }
  if (query.category_id) {
    params.set('category_id', query.category_id)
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

export const courseApi = {
  reference(signal?: AbortSignal): Promise<CourseReference> {
    return apiRequest<CourseReference>('/courses/reference', { signal })
  },
  list(query: CourseQuery, signal?: AbortSignal): Promise<CourseListResponse> {
    return apiRequest<CourseListResponse>(`/courses${buildQuery(query)}`, {
      signal,
    })
  },
  get(courseId: string, signal?: AbortSignal): Promise<CourseDetail> {
    return apiRequest<CourseDetail>(`/courses/${courseId}`, { signal })
  },
  create(payload: CourseCreateInput): Promise<CourseDetail> {
    return apiRequest<CourseDetail>('/courses', {
      method: 'POST',
      body: payload,
    })
  },
  update(courseId: string, payload: CourseUpdateInput): Promise<CourseDetail> {
    return apiRequest<CourseDetail>(`/courses/${courseId}`, {
      method: 'PATCH',
      body: payload,
    })
  },
  replaceEligibility(
    courseId: string,
    payload: CourseEligibilityInput,
  ): Promise<CourseDetail> {
    return apiRequest<CourseDetail>(`/courses/${courseId}/eligibility`, {
      method: 'PUT',
      body: payload,
    })
  },
  publish(courseId: string): Promise<CourseDetail> {
    return apiRequest<CourseDetail>(`/courses/${courseId}/publish`, {
      method: 'POST',
    })
  },
  archive(courseId: string): Promise<CourseDetail> {
    return apiRequest<CourseDetail>(`/courses/${courseId}/archive`, {
      method: 'POST',
    })
  },
  changeStatus(courseId: string, status: CourseStatus): Promise<CourseDetail> {
    return apiRequest<CourseDetail>(`/courses/${courseId}/status`, {
      method: 'PATCH',
      body: { status },
    })
  },
  createCategory(payload: CourseCategoryInput): Promise<CourseCategory> {
    return apiRequest<CourseCategory>('/courses/categories', {
      method: 'POST',
      body: payload,
    })
  },
  createOfficerType(payload: OfficerTypeInput): Promise<OfficerType> {
    return apiRequest<OfficerType>('/courses/officer-types', {
      method: 'POST',
      body: payload,
    })
  },
}
