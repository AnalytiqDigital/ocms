import { describe, expect, it } from 'vitest'

import {
  auditActionLabel,
  auditActionTone,
  auditApi,
} from '@/lib/audit'

describe('audit action presentation (PT-7.03)', () => {
  it('uses the curated label for known action types', () => {
    expect(auditActionLabel('nomination.override_injected')).toBe(
      'Override injection',
    )
    expect(auditActionLabel('officer.promoted')).toBe('Officer promoted')
    expect(auditActionLabel('settings.updated')).toBe('Settings updated')
    expect(auditActionLabel('eligibility.exception_approved')).toBe(
      'Eligibility exception',
    )
  })

  it('humanises unknown action types instead of showing the raw code', () => {
    expect(auditActionLabel('course.auto_retired')).toBe('Course Auto Retired')
  })

  it('gives override and rejection actions distinct tones', () => {
    const override = auditActionTone('nomination.override_injected')
    const removed = auditActionTone('nomination.override_removed')
    const fallback = auditActionTone('auth.login')

    expect(override).not.toBe(fallback)
    expect(removed).not.toBe(fallback)
    expect(override).not.toBe(removed)
  })
})

describe('audit export paths', () => {
  it('serialises the active filters and drops pagination', () => {
    expect(
      auditApi.exportPath(
        {
          q: 'Balogun',
          action_type: 'nomination.override_injected',
          date_from: '2026-11-01',
          date_to: '2026-11-30',
          page: 3,
          page_size: 25,
        },
        'csv',
      ),
    ).toBe(
      '/audit-logs/export?q=Balogun&action_type=nomination.override_injected&date_from=2026-11-01&date_to=2026-11-30&format=csv',
    )
  })

  it('falls back to an unfiltered export', () => {
    expect(auditApi.exportPath({}, 'pdf')).toBe(
      '/audit-logs/export?format=pdf',
    )
  })
})
