import { describe, expect, it } from 'vitest'

import { reportsApi } from '@/lib/reports'

describe('report export paths (PT-7.05)', () => {
  it('builds a CSV export path for every report', () => {
    expect(reportsApi.exportPath.officersByRank('csv')).toBe(
      '/reports/officers-by-rank/export?format=csv',
    )
    expect(reportsApi.exportPath.officersByCorps('csv')).toBe(
      '/reports/officers-by-corps/export?format=csv',
    )
    expect(reportsApi.exportPath.courseCompletion('csv')).toBe(
      '/reports/course-completion/export?format=csv',
    )
  })

  it('builds a PDF export path for every report', () => {
    expect(reportsApi.exportPath.officersByRank('pdf')).toBe(
      '/reports/officers-by-rank/export?format=pdf',
    )
    expect(reportsApi.exportPath.officersByCorps('pdf')).toBe(
      '/reports/officers-by-corps/export?format=pdf',
    )
    expect(reportsApi.exportPath.courseCompletion('pdf')).toBe(
      '/reports/course-completion/export?format=pdf',
    )
  })
})
