import type { FeedbackQuestion } from '@/types/assessment'

export interface SystemSettings {
  organization_name: string
  contact_email: string | null
  contact_phone: string | null
  business_timezone: string
  feedback_link_expire_hours: number
  feedback_default_instructions: string
  feedback_default_questions: FeedbackQuestion[]
  updated_at: string | null
}

export interface SystemSettingsUpdate {
  organization_name: string
  contact_email: string | null
  contact_phone: string | null
  feedback_link_expire_hours: number
  feedback_default_instructions: string
  feedback_default_questions: FeedbackQuestion[]
}

export interface SMTPStatus {
  configured: boolean
  host: string | null
  port: number
  sender_email: string | null
  security: string
  missing_variables: string[]
}

export interface SMTPTestEmailResult {
  message: string
}
