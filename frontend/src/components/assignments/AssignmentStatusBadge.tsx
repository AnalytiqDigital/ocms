import {
  ASSIGNMENT_STATUS_LABELS,
  ASSIGNMENT_STATUS_TONES,
} from '@/lib/assignments'
import type { AssignmentStatus } from '@/types/workflow'

interface AssignmentStatusBadgeProps {
  status: AssignmentStatus
}

export function AssignmentStatusBadge({
  status,
}: AssignmentStatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ring-1 ${ASSIGNMENT_STATUS_TONES[status]}`}
    >
      {ASSIGNMENT_STATUS_LABELS[status]}
    </span>
  )
}
