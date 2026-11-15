import {
  ELIGIBILITY_CATEGORY_LABELS,
  ELIGIBILITY_CATEGORY_TONES,
} from '@/lib/eligibility'
import type { EligibilityCategory } from '@/types/eligibility'

interface EligibilityCategoryBadgeProps {
  category: EligibilityCategory
}

export function EligibilityCategoryBadge({
  category,
}: EligibilityCategoryBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ring-1 ${ELIGIBILITY_CATEGORY_TONES[category]}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
      {ELIGIBILITY_CATEGORY_LABELS[category]}
    </span>
  )
}
