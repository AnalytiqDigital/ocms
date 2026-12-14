import type { CourseStatus } from '@/types/courses'

export interface UpcomingCourseAlert {
  course_id: string
  code: string
  title: string
  start_date: string
  status: CourseStatus
  eligible_officers: number
}

export interface DashboardSummary {
  as_of: string
  window_end: string
  window_days: number
  total_officers: number
  upcoming_courses: number
  eligible_officers: number
  eligible_assignments: number
  upcoming: UpcomingCourseAlert[]
}
