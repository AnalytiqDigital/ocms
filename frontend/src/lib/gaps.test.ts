import { describe, expect, it } from 'vitest'

import {
  DEFAULT_MIN_MONTHS_OVERDUE,
  MAX_BULK_OFFICERS,
  buildGapQuery,
  normalizeJustification,
  prepareBulkSelection,
  validateBulkJustification,
} from '@/lib/gaps'

describe('gap analysis query string (PT-12.07)', () => {
  it('omits blank filters and the default overdue threshold', () => {
    expect(
      buildGapQuery({
        rank_id: '',
        course_id: '',
        corps_id: '',
        intake_number: '   ',
        q: '  ',
        min_months_overdue: DEFAULT_MIN_MONTHS_OVERDUE,
        page: 1,
        page_size: 20,
      }),
    ).toBe('?page=1&page_size=20')
  })

  it('serializes every active filter', () => {
    const query = buildGapQuery({
      rank_id: 'rank-1',
      course_id: 'course-1',
      corps_id: 'corps-1',
      intake_number: ' 64 Regular ',
      q: ' Adeyemi ',
      min_months_overdue: 6,
      page: 2,
      page_size: 50,
    })
    const params = new URLSearchParams(query)

    expect(params.get('rank_id')).toBe('rank-1')
    expect(params.get('course_id')).toBe('course-1')
    expect(params.get('corps_id')).toBe('corps-1')
    expect(params.get('intake_number')).toBe('64 Regular')
    expect(params.get('q')).toBe('Adeyemi')
    expect(params.get('min_months_overdue')).toBe('6')
    expect(params.get('page')).toBe('2')
    expect(params.get('page_size')).toBe('50')
  })

  it('includes a zero threshold when the caller overrides the default', () => {
    expect(buildGapQuery({ min_months_overdue: 0 })).toBe('')
    expect(buildGapQuery({ min_months_overdue: 1 })).toBe('?min_months_overdue=1')
  })
})

describe('bulk nomination selection (PT-12.09)', () => {
  it('rejects an empty selection', () => {
    expect(prepareBulkSelection([]).error).toMatch(/at least one/i)
  })

  it('de-duplicates repeated officer ids', () => {
    const selection = prepareBulkSelection(['one', 'one', 'two'])
    expect(selection.error).toBeNull()
    expect(selection.officerIds).toEqual(['one', 'two'])
  })

  it('rejects more than the backend batch cap', () => {
    const ids = Array.from({ length: MAX_BULK_OFFICERS + 1 }, (_, index) => `o-${index}`)
    expect(prepareBulkSelection(ids).error).toMatch(
      new RegExp(`at most ${MAX_BULK_OFFICERS}`),
    )
  })

  it('accepts exactly the batch cap', () => {
    const ids = Array.from({ length: MAX_BULK_OFFICERS }, (_, index) => `o-${index}`)
    expect(prepareBulkSelection(ids).error).toBeNull()
  })
})

describe('bulk nomination justification (PT-12.09)', () => {
  it('requires a reason', () => {
    expect(validateBulkJustification('   ')).toMatch(/state why/i)
  })

  it('requires at least ten characters after collapsing whitespace', () => {
    expect(validateBulkJustification('too   short')).toMatch(/at least 10/i)
    expect(validateBulkJustification('0123456789')).toBeNull()
  })

  it('collapses internal whitespace', () => {
    expect(normalizeJustification('  Career   progression  gap ')).toBe(
      'Career progression gap',
    )
  })
})
