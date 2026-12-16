import { apiRequest } from '@/lib/api'
import type {
  SMTPStatus,
  SMTPTestEmailResult,
  SystemSettings,
  SystemSettingsUpdate,
} from '@/types/settings'

export const settingsApi = {
  get(signal?: AbortSignal): Promise<SystemSettings> {
    return apiRequest<SystemSettings>('/settings', { signal })
  },

  update(body: SystemSettingsUpdate): Promise<SystemSettings> {
    return apiRequest<SystemSettings>('/settings', { method: 'PUT', body })
  },

  smtpStatus(signal?: AbortSignal): Promise<SMTPStatus> {
    return apiRequest<SMTPStatus>('/settings/integrations/smtp', { signal })
  },

  sendSmtpTest(recipient: string): Promise<SMTPTestEmailResult> {
    return apiRequest<SMTPTestEmailResult>('/settings/integrations/smtp/test', {
      method: 'POST',
      body: { recipient },
    })
  },
}
