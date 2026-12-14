import type { CourseStatus } from '@/types/courses'
import type { NominationStatus } from '@/types/workflow'

export interface UpcomingCourseAlert {
  course_id: string
  code: string
  title: string
  start_date: string
  status: CourseStatus
  eligible_officers: number
}

export interface DashboardCourseItem {
  id: string
  code: string
  title: string
  status: CourseStatus
  start_date: string | null
}

export interface DashboardNominationItem {
  id: string
  course_code: string
  course_title: string
  officer_name: string
  service_number: string
  status: NominationStatus
  updated_at: string
}

export interface DashboardSummary {
  as_of: string
  window_end: string
  window_days: number
  total_officers: number
  active_courses: number
  pending_nominations: number
  attendance_rate: number | null
  nomination_queue_visible: boolean
  upcoming_courses: number
  eligible_officers: number
  eligible_assignments: number
  upcoming: UpcomingCourseAlert[]
  course_pipeline: DashboardCourseItem[]
  nomination_queue: DashboardNominationItem[]
}
