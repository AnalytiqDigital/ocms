import { describe, expect, it } from 'vitest'

import {
  configuredPrerequisiteCount,
  eligibilityCriteriaCount,
  eligibilityDraftError,
  eligibilityDraftFromCourse,
  eligibilityInputFromDraft,
  emptyEligibilityDraft,
  emptyPrerequisiteDraft,
  type EligibilityDraft,
} from '@/lib/courseEligibility'
import type { CourseDetail } from '@/types/courses'

function draftWith(
  patch: Partial<EligibilityDraft> = {},
): EligibilityDraft {
  return {
    ...emptyEligibilityDraft(),
    eligible_rank_ids: ['rank-capt'],
    eligible_corps_ids: ['corps-inf'],
    prerequisites: [
      {
        ...emptyPrerequisiteDraft(),
        requirement: 'Five years commissioned service',
      },
    ],
    ...patch,
  }
}

describe('course eligibility triad (PT-3.02, PT-3.03, PT-3.04)', () => {
  it('requires at least one eligible rank', () => {
    expect(eligibilityDraftError(draftWith({ eligible_rank_ids: [] }))).toMatch(
      /eligible rank/i,
    )
  })

  it('requires at least one eligible corps', () => {
    expect(eligibilityDraftError(draftWith({ eligible_corps_ids: [] }))).toMatch(
      /eligible corps/i,
    )
  })

  it('rejects a blank prerequisite row', () => {
    expect(
      eligibilityDraftError(
        draftWith({ prerequisites: [emptyPrerequisiteDraft()] }),
      ),
    ).toMatch(/prerequisite/i)
  })

  it('accepts a configuration with no prerequisite rows', () => {
    expect(eligibilityDraftError(draftWith({ prerequisites: [] }))).toBeNull()
  })

  it('accepts a complete configuration', () => {
    expect(eligibilityDraftError(draftWith())).toBeNull()
  })

  it('rejects duplicate prerequisite courses', () => {
    const entry = { ...emptyPrerequisiteDraft(), prerequisite_course_id: 'course-1' }
    expect(
      eligibilityDraftError(
        draftWith({ prerequisites: [entry, { ...entry, key: 'second' }] }),
      ),
    ).toMatch(/only be listed once/i)
  })
})

describe('prerequisite completeness (PT-3.11)', () => {
  it('ignores blank rows when counting configured prerequisites', () => {
    expect(
      configuredPrerequisiteCount(
        draftWith({ prerequisites: [emptyPrerequisiteDraft()] }),
      ),
    ).toBe(0)
  })

  it('counts a written entry requirement', () => {
    expect(configuredPrerequisiteCount(draftWith())).toBe(1)
  })

  it('counts the configured criteria', () => {
    expect(eligibilityCriteriaCount(draftWith())).toBe(3)
    expect(eligibilityCriteriaCount(draftWith({ prerequisites: [] }))).toBe(2)
  })

  it('trims and normalises the API payload', () => {
    const payload = eligibilityInputFromDraft(
      draftWith({
        min_time_in_rank_months: '',
        min_years_of_service: '4',
        additional_requirements: '  Security clearance.  ',
        prerequisites: [
          {
            ...emptyPrerequisiteDraft(),
            requirement: '  Signals advanced course  ',
            notes: '  Verify transcript  ',
          },
        ],
      }),
    )

    expect(payload.min_time_in_rank_months).toBe(0)
    expect(payload.min_years_of_service).toBe(4)
    expect(payload.additional_requirements).toBe('Security clearance.')
    expect(payload.prerequisites[0]?.requirement).toBe(
      'Signals advanced course',
    )
    expect(payload.prerequisites[0]?.notes).toBe('Verify transcript')
  })
})

describe('eligibilityDraftFromCourse', () => {
  it('returns an empty configuration when the course has no rule', () => {
    const draft = eligibilityDraftFromCourse({
      eligibility: null,
    } as unknown as CourseDetail)

    expect(draft.eligible_rank_ids).toEqual([])
    expect(draft.eligible_corps_ids).toEqual([])
    expect(draft.prerequisites).toHaveLength(0)
  })

  it('maps an existing rule into the editable draft', () => {
    const draft = eligibilityDraftFromCourse({
      eligibility: {
        eligible_ranks: [{ id: 'rank-capt' }],
        eligible_corps: [{ id: 'corps-inf' }],
        eligible_officer_types: [{ id: 'type-reg' }],
        min_time_in_rank_months: 24,
        min_years_of_service: 9,
        additional_requirements: 'Security clearance.',
        prerequisites: [
          {
            prerequisite_course: { id: 'course-1' },
            requirement: 'Signals advanced course',
            is_mandatory: true,
            notes: '',
          },
        ],
      },
    } as unknown as CourseDetail)

    expect(draft.eligible_rank_ids).toEqual(['rank-capt'])
    expect(draft.eligible_corps_ids).toEqual(['corps-inf'])
    expect(draft.eligible_officer_type_ids).toEqual(['type-reg'])
    expect(draft.min_time_in_rank_months).toBe('24')
    expect(draft.min_years_of_service).toBe('9')
    expect(draft.prerequisites[0]?.prerequisite_course_id).toBe('course-1')
  })
})
