import { describe, expect, it } from 'vitest'

import {
  LEGACY_STATUS_LABELS,
  MAX_LEGACY_UPLOAD_BYTES,
  MIN_REJECTION_NOTES,
  normalizeReviewNotes,
  validateConfirmation,
  validateLegacyFile,
  validateRejection,
} from '@/lib/legacy'

function fakeFile(name: string, size = 1024): File {
  return { name, size } as File
}

describe('legacy certificate upload guard (PT-12.02)', () => {
  it('rejects an empty file', () => {
    expect(validateLegacyFile(fakeFile('scan.png', 0))).toMatch(/empty/i)
  })

  it('rejects an unsupported extension', () => {
    expect(validateLegacyFile(fakeFile('certificate.pdf'))).toMatch(/PNG, JPEG, TIFF/i)
  })

  it('accepts every supported scan format', () => {
    for (const extension of ['png', 'jpg', 'jpeg', 'tif', 'tiff', 'bmp', 'webp', 'gif']) {
      expect(validateLegacyFile(fakeFile(`scan.${extension}`))).toBeNull()
    }
  })

  it('rejects a file above the upload limit', () => {
    expect(
      validateLegacyFile(fakeFile('scan.png', MAX_LEGACY_UPLOAD_BYTES + 1)),
    ).toMatch(/10 MB/)
  })
})

describe('legacy certificate confirmation (PT-12.03)', () => {
  it('requires a course', () => {
    expect(validateConfirmation('', '2024-06-01')).toMatch(/choose the course/i)
  })

  it('requires a completion date', () => {
    expect(validateConfirmation('course-1', '')).toMatch(/completion date/i)
  })

  it('accepts a course and date', () => {
    expect(validateConfirmation('course-1', '2024-06-01')).toBeNull()
  })
})

describe('legacy certificate rejection (PT-12.04)', () => {
  it('requires a reason of at least five characters', () => {
    expect(validateRejection('   ')).toMatch(/state why/i)
    expect(validateRejection('bad')).toMatch(
      new RegExp(`at least ${MIN_REJECTION_NOTES}`),
    )
    expect(validateRejection('blurred scan')).toBeNull()
  })

  it('collapses whitespace before validating', () => {
    expect(normalizeReviewNotes('  blurred \n scan ')).toBe('blurred scan')
  })
})

describe('legacy status presentation', () => {
  it('labels every review state', () => {
    expect(LEGACY_STATUS_LABELS).toEqual({
      pending_review: 'Pending review',
      confirmed: 'Confirmed',
      rejected: 'Rejected',
    })
  })
})
