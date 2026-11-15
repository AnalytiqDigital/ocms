export type LegacyDocumentStatus = 'pending_review' | 'confirmed' | 'rejected'

export interface LegacyOfficerReference {
  id: string
  service_number: string
  full_name: string
}

export interface LegacyCourseReference {
  id: string
  code: string
  title: string
}

export interface LegacyDocumentSummary {
  id: string
  status: LegacyDocumentStatus
  officer: LegacyOfficerReference
  original_filename: string
  content_type: string
  size_bytes: number
  ocr_engine: string
  ocr_confidence: number | null
  parsed_course_title: string | null
  parsed_course_code: string | null
  parsed_completion_date: string | null
  parsed_grade: string | null
  matched_course: LegacyCourseReference | null
  match_confidence: number | null
  draft_warnings: string[]
  review_notes: string
  reviewed_at: string | null
  confirmed_record_id: string | null
  created_at: string
}

export interface LegacyDocumentDetail extends LegacyDocumentSummary {
  raw_text: string
}

export interface LegacyDocumentListResponse {
  items: LegacyDocumentSummary[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface LegacyDocumentQuery {
  officer_id?: string
  status?: LegacyDocumentStatus
  q?: string
  page?: number
  page_size?: number
}

export interface LegacyDocumentConfirmInput {
  course_id?: string
  completion_date?: string
  grade?: string
  remarks?: string
  review_notes?: string
}

export interface LegacyDocumentRejectInput {
  review_notes: string
}
