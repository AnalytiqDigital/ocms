import {
  COURSE_STATUS_LABELS,
  COURSE_STATUS_TONES,
} from '@/lib/courses'
import type { CourseStatus } from '@/types/courses'

interface CourseStatusBadgeProps {
  status: CourseStatus
}

export function CourseStatusBadge({ status }: CourseStatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ring-1 ${COURSE_STATUS_TONES[status]}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
      {COURSE_STATUS_LABELS[status]}
    </span>
  )
}
