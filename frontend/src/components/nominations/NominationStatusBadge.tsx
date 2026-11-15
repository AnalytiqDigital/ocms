import {
  NOMINATION_STATUS_LABELS,
  NOMINATION_STATUS_TONES,
} from '@/lib/nominations'
import type { NominationStatus } from '@/types/workflow'

interface NominationStatusBadgeProps {
  status: NominationStatus
}

export function NominationStatusBadge({ status }: NominationStatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ring-1 ${NOMINATION_STATUS_TONES[status]}`}
    >
      {NOMINATION_STATUS_LABELS[status]}
    </span>
  )
}
