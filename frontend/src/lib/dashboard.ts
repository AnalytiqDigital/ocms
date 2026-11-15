import { apiRequest } from '@/lib/api'
import type { DashboardSummary } from '@/types/dashboard'

export const dashboardApi = {
  summary(signal?: AbortSignal): Promise<DashboardSummary> {
    return apiRequest<DashboardSummary>('/dashboard/summary', { signal })
  },
}
