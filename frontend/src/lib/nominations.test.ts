import { describe, expect, it } from 'vitest'

import {
  NOMINATION_ACTION_ENDPOINTS,
  NOMINATION_ACTION_LABELS,
  NOMINATION_BOARD_COLUMNS,
  NOMINATION_TRANSITION_LABELS,
  buildNominationQuery,
  groupNominations,
  isOpenNomination,
  isRemovableNomination,
  nominationQueueCount,
  normalizeComment,
  validateDecisionComment,
  validateOverrideJustification,
} from '@/lib/nominations'
import { buildAssignmentQuery } from '@/lib/assignments'
import type {
  AssignmentQuery,
  Nomination,
  NominationAction,
  NominationStatus,
} from '@/types/workflow'

function nomination(id: string, status: NominationStatus): Nomination {
  return { id, status } as Nomination
}

describe('nomination query serialisation', () => {
  it('omits blank filters and trims the search term', () => {
    expect(buildNominationQuery({ q: '  Balogun ', page: 2 })).toBe(
      '?q=Balogun&page=2',
    )
    expect(buildNominationQuery({})).toBe('')
    expect(buildNominationQuery({ q: '   ' })).toBe('')
  })

  it('serialises status and course filters', () => {
    expect(
      buildNominationQuery({
        status: 'under_review',
        course_id: 'course-1',
        page_size: 20,
      }),
    ).toBe('?status=under_review&course_id=course-1&page_size=20')
  })

  it('builds the assignment roster query', () => {
    const query: AssignmentQuery = {
      course_id: 'course-1',
      status: 'completed',
      q: '  Ade ',
      page: 1,
    }
    expect(buildAssignmentQuery(query)).toBe(
      '?course_id=course-1&status=completed&q=Ade&page=1',
    )
  })
})

describe('nomination board grouping (PT-5.01, PT-5.03)', () => {
  it('places every workflow status in exactly one column', () => {
    const statuses: NominationStatus[] = [
      'draft',
      'submitted',
      'under_review',
      'recommended',
      'approved',
      'rejected',
      'returned_for_correction',
      'withdrawn',
    ]
    const grouped = groupNominations(
      statuses.map((status) => nomination(status, status)),
    )
    const placed = Object.values(grouped).flat()
    expect(placed).toHaveLength(statuses.length)
    expect(grouped.intake?.map((item) => item.id)).toEqual(['submitted'])
    expect(grouped.under_review?.map((item) => item.id)).toEqual([
      'under_review',
    ])
    expect(grouped.recommended?.map((item) => item.id)).toEqual([
      'recommended',
    ])
    expect(grouped.approved?.map((item) => item.id)).toEqual(['approved'])
    expect(grouped.corrections?.map((item) => item.id)).toEqual([
      'draft',
      'returned_for_correction',
    ])
    expect(grouped.closed?.map((item) => item.id)).toEqual([
      'rejected',
      'withdrawn',
    ])
  })

  it('creates an empty bucket for each configured column', () => {
    const grouped = groupNominations([])
    expect(Object.keys(grouped)).toHaveLength(NOMINATION_BOARD_COLUMNS.length)
    for (const column of NOMINATION_BOARD_COLUMNS) {
      expect(grouped[column.key]).toEqual([])
    }
  })
})

describe('nomination queue metrics', () => {
  it('counts only decision-stage nominations', () => {
    expect(
      nominationQueueCount({
        total: 10,
        draft: 2,
        submitted: 3,
        under_review: 1,
        recommended: 2,
        approved: 1,
        rejected: 1,
        returned_for_correction: 0,
        withdrawn: 0,
      }),
    ).toBe(6)
  })

  it('treats correction and draft statuses as open for rework', () => {
    expect(isOpenNomination('returned_for_correction')).toBe(true)
    expect(isOpenNomination('draft')).toBe(true)
    expect(isOpenNomination('approved')).toBe(false)
    expect(isOpenNomination('rejected')).toBe(false)
    expect(isOpenNomination('withdrawn')).toBe(false)
  })
})

describe('decision comment validation (PT-5.05, PT-5.06)', () => {
  it('requires a reason when rejecting', () => {
    expect(validateDecisionComment('rejected', '')).toMatch(/reason/i)
    expect(validateDecisionComment('rejected', 'No')).toMatch(/10 characters/)
    expect(validateDecisionComment('rejected', 'Not required this cycle')).toBeNull()
  })

  it('requires correction guidance when returning', () => {
    expect(validateDecisionComment('returned', '   ')).toMatch(/correct/i)
    expect(validateDecisionComment('returned', 'Too short')).toMatch(
      /10 characters/,
    )
    expect(
      validateDecisionComment('returned', 'Attach the updated recommendation'),
    ).toBeNull()
  })

  it('keeps approval comments optional', () => {
    expect(validateDecisionComment('approved', '')).toBeNull()
    expect(validateDecisionComment('review_started', '')).toBeNull()
    expect(validateDecisionComment('withdrawn', '')).toBeNull()
  })

  it('normalises whitespace before submitting', () => {
    expect(normalizeComment('  Recommended   for\napproval  ')).toBe(
      'Recommended for approval',
    )
  })
})

describe('workflow action metadata', () => {
  const transitionActions: NominationAction[] = [
    'submitted',
    'review_started',
    'recommended',
    'approved',
    'rejected',
    'returned',
    'withdrawn',
  ]

  it('has a label and endpoint for every transition action', () => {
    for (const action of transitionActions) {
      expect(NOMINATION_TRANSITION_LABELS[action]).toBeTruthy()
      expect(NOMINATION_ACTION_ENDPOINTS[action]).toBeTruthy()
    }
  })

  it('does not expose a transition endpoint for the created audit action', () => {
    expect(NOMINATION_ACTION_ENDPOINTS.created).toBeUndefined()
  })
})

describe('manual override helpers (PT-5.13, PT-5.14)', () => {
  it('requires a justification of at least ten characters', () => {
    expect(validateOverrideJustification('   ')).toMatch(/reason/i)
    expect(validateOverrideJustification('Too short')).toMatch(/10 characters/)
    expect(
      validateOverrideJustification(
        'Command directed placement for the operational readiness cycle.',
      ),
    ).toBeNull()
  })

  it('labels the override audit actions', () => {
    expect(NOMINATION_ACTION_LABELS.override_injected).toMatch(/override/i)
    expect(NOMINATION_ACTION_LABELS.override_removed).toMatch(/override/i)
    expect(NOMINATION_ACTION_ENDPOINTS.override_injected).toBeUndefined()
    expect(NOMINATION_ACTION_ENDPOINTS.override_removed).toBeUndefined()
  })

  it('treats every active status as removable', () => {
    for (const status of [
      'draft',
      'submitted',
      'under_review',
      'recommended',
      'returned_for_correction',
      'approved',
    ] as NominationStatus[]) {
      expect(isRemovableNomination(status)).toBe(true)
    }
    expect(isRemovableNomination('rejected')).toBe(false)
    expect(isRemovableNomination('withdrawn')).toBe(false)
  })
})
