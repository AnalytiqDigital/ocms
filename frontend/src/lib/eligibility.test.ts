import { describe, expect, it } from 'vitest'

import {
  ELIGIBILITY_CATEGORY_LABELS,
  ELIGIBILITY_CATEGORY_ORDER,
  ELIGIBILITY_CATEGORY_TONES,
  ELIGIBILITY_CHECK_LABELS,
  ELIGIBILITY_CHECK_TONES,
  EXCEPTION_REASON_MAX_LENGTH,
  isExceptionCandidate,
  normalizeExceptionReason,
  validateExceptionReason,
} from '@/lib/eligibility'
import type {
  EligibilityCategory,
  EligibilityCheckStatus,
} from '@/types/eligibility'

describe('exception audit reason (PT-4.08)', () => {
  it('requires a non-blank audit reason', () => {
    expect(validateExceptionReason('   ')).toMatch(/justification/i)
  })

  it('rejects a reason shorter than ten characters', () => {
    expect(validateExceptionReason('too short')).toMatch(/at least 10/i)
  })

  it('accepts a reason of exactly ten characters', () => {
    expect(validateExceptionReason('0123456789')).toBeNull()
  })

  it('rejects a reason longer than the backend limit', () => {
    expect(validateExceptionReason('a'.repeat(EXCEPTION_REASON_MAX_LENGTH + 1))).toMatch(
      /must not exceed/i,
    )
  })

  it('collapses whitespace before checking length', () => {
    expect(validateExceptionReason('short    one')).toMatch(/at least 10/i)
  })

  it('normalizes internal and leading whitespace', () => {
    expect(normalizeExceptionReason('  Command   waiver \n granted ')).toBe(
      'Command waiver granted',
    )
  })
})

describe('exception eligibility (PT-4.08)', () => {
  it('only allows exceptions for failed or unverified outcomes', () => {
    expect(isExceptionCandidate('not_eligible')).toBe(true)
    expect(isExceptionCandidate('pending_verification')).toBe(true)
    expect(isExceptionCandidate('eligible')).toBe(false)
    expect(isExceptionCandidate('exception_approved')).toBe(false)
  })
})

describe('eligibility presentation (PT-4.01)', () => {
  const categories: EligibilityCategory[] = [
    'eligible',
    'not_eligible',
    'pending_verification',
    'exception_approved',
  ]
  const statuses: EligibilityCheckStatus[] = ['pass', 'fail', 'pending', 'info']

  it('labels and tones every category', () => {
    for (const category of categories) {
      expect(ELIGIBILITY_CATEGORY_LABELS[category]).toBeTruthy()
      expect(ELIGIBILITY_CATEGORY_TONES[category]).toBeTruthy()
    }
  })

  it('orders every category exactly once', () => {
    expect([...ELIGIBILITY_CATEGORY_ORDER].sort()).toEqual([...categories].sort())
    expect(new Set(ELIGIBILITY_CATEGORY_ORDER).size).toBe(categories.length)
  })

  it('labels and tones every check status', () => {
    for (const status of statuses) {
      expect(ELIGIBILITY_CHECK_LABELS[status]).toBeTruthy()
      expect(ELIGIBILITY_CHECK_TONES[status]).toBeTruthy()
    }
  })
})
