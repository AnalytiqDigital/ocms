import type {
  CourseDetail,
  CourseEligibilityInput,
  CoursePrerequisiteInput,
} from '@/types/courses'

export interface PrerequisiteDraft {
  key: string
  prerequisite_course_id: string
  requirement: string
  is_mandatory: boolean
  notes: string
}

export interface EligibilityDraft {
  eligible_rank_ids: string[]
  eligible_corps_ids: string[]
  eligible_officer_type_ids: string[]
  min_time_in_rank_months: string
  min_years_of_service: string
  additional_requirements: string
  prerequisites: PrerequisiteDraft[]
}

let prerequisiteKeySeed = 0

function nextPrerequisiteKey(): string {
  prerequisiteKeySeed += 1
  return `prerequisite-${prerequisiteKeySeed}`
}

export function emptyPrerequisiteDraft(): PrerequisiteDraft {
  return {
    key: nextPrerequisiteKey(),
    prerequisite_course_id: '',
    requirement: '',
    is_mandatory: true,
    notes: '',
  }
}

export function emptyEligibilityDraft(): EligibilityDraft {
  return {
    eligible_rank_ids: [],
    eligible_corps_ids: [],
    eligible_officer_type_ids: [],
    min_time_in_rank_months: '0',
    min_years_of_service: '0',
    additional_requirements: '',
    prerequisites: [],
  }
}

export function eligibilityDraftFromCourse(course: CourseDetail): EligibilityDraft {
  const eligibility = course.eligibility
  if (!eligibility) {
    return emptyEligibilityDraft()
  }
  return {
    eligible_rank_ids: eligibility.eligible_ranks.map((rank) => rank.id),
    eligible_corps_ids: eligibility.eligible_corps.map((corps) => corps.id),
    eligible_officer_type_ids: eligibility.eligible_officer_types.map(
      (officerType) => officerType.id,
    ),
    min_time_in_rank_months: String(eligibility.min_time_in_rank_months),
    min_years_of_service: String(eligibility.min_years_of_service),
    additional_requirements: eligibility.additional_requirements,
    prerequisites: eligibility.prerequisites.map((entry) => ({
      key: nextPrerequisiteKey(),
      prerequisite_course_id: entry.prerequisite_course?.id ?? '',
      requirement: entry.requirement,
      is_mandatory: entry.is_mandatory,
      notes: entry.notes,
    })),
  }
}

export function eligibilityInputFromDraft(
  draft: EligibilityDraft,
): CourseEligibilityInput {
  const prerequisites: CoursePrerequisiteInput[] = draft.prerequisites.map(
    (entry) => ({
      prerequisite_course_id: entry.prerequisite_course_id || null,
      requirement: entry.requirement.trim(),
      is_mandatory: entry.is_mandatory,
      notes: entry.notes.trim(),
    }),
  )

  return {
    eligible_rank_ids: draft.eligible_rank_ids,
    eligible_corps_ids: draft.eligible_corps_ids,
    eligible_officer_type_ids: draft.eligible_officer_type_ids,
    min_time_in_rank_months: Number(draft.min_time_in_rank_months || 0),
    min_years_of_service: Number(draft.min_years_of_service || 0),
    additional_requirements: draft.additional_requirements.trim(),
    prerequisites,
  }
}

export function eligibilityDraftError(draft: EligibilityDraft): string | null {
  if (draft.eligible_rank_ids.length === 0) {
    return 'Select at least one eligible rank. Rank is a mandatory qualifying criterion.'
  }
  if (draft.eligible_corps_ids.length === 0) {
    return 'Select at least one eligible corps. Corps is a mandatory qualifying criterion.'
  }

  const courseIds = draft.prerequisites
    .map((entry) => entry.prerequisite_course_id)
    .filter((value): value is string => Boolean(value))
  if (new Set(courseIds).size !== courseIds.length) {
    return 'A prerequisite course can only be listed once.'
  }

  for (const entry of draft.prerequisites) {
    if (!entry.prerequisite_course_id && !entry.requirement.trim()) {
      return 'Each prerequisite needs a prior course or a written entry requirement.'
    }
  }

  const months = Number(draft.min_time_in_rank_months || 0)
  const years = Number(draft.min_years_of_service || 0)
  if (!Number.isInteger(months) || months < 0 || months > 240) {
    return 'Minimum time in rank must be a whole number between 0 and 240 months.'
  }
  if (!Number.isInteger(years) || years < 0 || years > 60) {
    return 'Minimum years of service must be a whole number between 0 and 60.'
  }

  return null
}

export function configuredPrerequisiteCount(draft: EligibilityDraft): number {
  return draft.prerequisites.filter(
    (entry) =>
      Boolean(entry.prerequisite_course_id) || entry.requirement.trim().length > 0,
  ).length
}

export function eligibilityCriteriaCount(draft: EligibilityDraft): number {
  let count = 0
  if (draft.eligible_rank_ids.length > 0) count += 1
  if (draft.eligible_corps_ids.length > 0) count += 1
  if (configuredPrerequisiteCount(draft) > 0) count += 1
  return count
}
