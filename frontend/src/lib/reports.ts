import { apiRequest } from '@/lib/api'
import type { CompletionReport, CorpsReport, RankReport } from '@/types/reports'

export const reportsApi = {
  officersByRank(signal?: AbortSignal): Promise<RankReport> {
    return apiRequest<RankReport>('/reports/officers-by-rank', { signal })
  },
  officersByCorps(signal?: AbortSignal): Promise<CorpsReport> {
    return apiRequest<CorpsReport>('/reports/officers-by-corps', { signal })
  },
  courseCompletion(signal?: AbortSignal): Promise<CompletionReport> {
    return apiRequest<CompletionReport>('/reports/course-completion', { signal })
  },
  exportPath: {
    officersByRank: (format: 'csv' | 'pdf') =>
      `/reports/officers-by-rank/export?format=${format}`,
    officersByCorps: (format: 'csv' | 'pdf') =>
      `/reports/officers-by-corps/export?format=${format}`,
    courseCompletion: (format: 'csv' | 'pdf') =>
      `/reports/course-completion/export?format=${format}`,
  },
}
