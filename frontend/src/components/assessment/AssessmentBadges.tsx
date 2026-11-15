import {
  ATTENDANCE_STATUS_LABELS,
  ATTENDANCE_STATUS_TONES,
  COMPLETION_STATUS_LABELS,
  COMPLETION_STATUS_TONES,
  FEEDBACK_REQUEST_LABELS,
  FEEDBACK_REQUEST_TONES,
  FEEDBACK_STATUS_LABELS,
  FEEDBACK_STATUS_TONES,
  GRADE_LABELS,
  GRADE_TONES,
} from '@/lib/assessment'
import type {
  AttendanceStatus,
  CompletionStatus,
  CourseGradeValue,
  FeedbackRequestStatus,
  FeedbackResponseStatus,
} from '@/types/assessment'

function Badge({ label, tone }: { label: string; tone: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ring-1 ${tone}`}
    >
      {label}
    </span>
  )
}

export function AttendanceStatusBadge({
  status,
}: {
  status: AttendanceStatus
}) {
  return (
    <Badge
      label={ATTENDANCE_STATUS_LABELS[status]}
      tone={ATTENDANCE_STATUS_TONES[status]}
    />
  )
}

export function CompletionStatusBadge({
  status,
}: {
  status: CompletionStatus
}) {
  return (
    <Badge
      label={COMPLETION_STATUS_LABELS[status]}
      tone={COMPLETION_STATUS_TONES[status]}
    />
  )
}

export function FeedbackRequestBadge({
  status,
}: {
  status: FeedbackRequestStatus
}) {
  return (
    <Badge
      label={FEEDBACK_REQUEST_LABELS[status]}
      tone={FEEDBACK_REQUEST_TONES[status]}
    />
  )
}

export function FeedbackStatusBadge({
  status,
}: {
  status: FeedbackResponseStatus
}) {
  return (
    <Badge
      label={FEEDBACK_STATUS_LABELS[status]}
      tone={FEEDBACK_STATUS_TONES[status]}
    />
  )
}

export function GradeBadge({ grade }: { grade: CourseGradeValue }) {
  return <Badge label={GRADE_LABELS[grade]} tone={GRADE_TONES[grade]} />
}
