import { apiRequest, apiUpload } from '@/lib/api'
import type {
  LegacyDocumentConfirmInput,
  LegacyDocumentDetail,
  LegacyDocumentListResponse,
  LegacyDocumentQuery,
  LegacyDocumentRejectInput,
  LegacyDocumentStatus,
} from '@/types/legacy'

/** Matches the backend OCR upload guard when the server default is in force. */
export const MAX_LEGACY_UPLOAD_MB = 10
export const MAX_LEGACY_UPLOAD_BYTES = MAX_LEGACY_UPLOAD_MB * 1024 * 1024
export const LEGACY_ACCEPTED_EXTENSIONS = ['png', 'jpg', 'jpeg', 'tif', 'tiff', 'bmp', 'webp', 'gif'] as const
export const MIN_REJECTION_NOTES = 5

export const LEGACY_STATUS_LABELS: Record<LegacyDocumentStatus, string> = {
  pending_review: 'Pending review',
  confirmed: 'Confirmed',
  rejected: 'Rejected',
}

export const LEGACY_STATUS_TONES: Record<LegacyDocumentStatus, string> = {
  pending_review: 'bg-amber-50 text-amber-700 ring-amber-200',
  confirmed: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  rejected: 'bg-red-50 text-red-700 ring-red-200',
}

function extensionOf(filename: string): string {
  const dot = filename.lastIndexOf('.')
  return dot === -1 ? '' : filename.slice(dot + 1).toLowerCase()
}

export function validateLegacyFile(file: File): string | null {
  if (file.size === 0) {
    return 'The selected file is empty.'
  }
  if (file.size > MAX_LEGACY_UPLOAD_BYTES) {
    return `Certificate scans are limited to ${MAX_LEGACY_UPLOAD_MB} MB.`
  }
  const extension = extensionOf(file.name)
  if (!(LEGACY_ACCEPTED_EXTENSIONS as readonly string[]).includes(extension)) {
    return 'Upload the certificate as PNG, JPEG, TIFF, BMP, WEBP, or GIF.'
  }
  return null
}

export function normalizeReviewNotes(value: string): string {
  return value.trim().replace(/\s+/g, ' ')
}

export function validateConfirmation(
  courseId: string,
  completionDate: string,
): string | null {
  if (!courseId) {
    return 'Choose the course this certificate proves the officer completed.'
  }
  if (!completionDate) {
    return 'Confirm the certificate completion date before saving.'
  }
  return null
}

export function validateRejection(value: string): string | null {
  const cleaned = normalizeReviewNotes(value)
  if (!cleaned) {
    return 'State why this certificate cannot be accepted.'
  }
  if (cleaned.length < MIN_REJECTION_NOTES) {
    return `The rejection reason must be at least ${MIN_REJECTION_NOTES} characters.`
  }
  return null
}

function buildQuery(query: LegacyDocumentQuery): string {
  const params = new URLSearchParams()
  if (query.officer_id) {
    params.set('officer_id', query.officer_id)
  }
  if (query.status) {
    params.set('status', query.status)
  }
  if (query.q?.trim()) {
    params.set('q', query.q.trim())
  }
  if (query.page !== undefined) {
    params.set('page', String(query.page))
  }
  if (query.page_size !== undefined) {
    params.set('page_size', String(query.page_size))
  }
  const serialized = params.toString()
  return serialized ? `?${serialized}` : ''
}

export const legacyApi = {
  upload(officerId: string, file: File): Promise<LegacyDocumentDetail> {
    const formData = new FormData()
    formData.append('file', file)
    return apiUpload<LegacyDocumentDetail>(
      `/legacy-documents/officers/${officerId}`,
      formData,
    )
  },
  list(
    query: LegacyDocumentQuery,
    signal?: AbortSignal,
  ): Promise<LegacyDocumentListResponse> {
    return apiRequest<LegacyDocumentListResponse>(
      `/legacy-documents${buildQuery(query)}`,
      { signal },
    )
  },
  get(documentId: string, signal?: AbortSignal): Promise<LegacyDocumentDetail> {
    return apiRequest<LegacyDocumentDetail>(`/legacy-documents/${documentId}`, {
      signal,
    })
  },
  confirm(
    documentId: string,
    payload: LegacyDocumentConfirmInput,
  ): Promise<LegacyDocumentDetail> {
    return apiRequest<LegacyDocumentDetail>(
      `/legacy-documents/${documentId}/confirm`,
      { method: 'POST', body: payload },
    )
  },
  reject(
    documentId: string,
    payload: LegacyDocumentRejectInput,
  ): Promise<LegacyDocumentDetail> {
    return apiRequest<LegacyDocumentDetail>(
      `/legacy-documents/${documentId}/reject`,
      { method: 'POST', body: payload },
    )
  },
}
