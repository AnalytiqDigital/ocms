import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  FileImage,
  LoaderCircle,
  RefreshCw,
  ScanText,
  Upload,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { LegacyDocumentDialog } from '@/components/legacy/LegacyDocumentDialog'
import { ApiError } from '@/lib/api'
import { formatDateTime } from '@/lib/format'
import {
  LEGACY_ACCEPTED_EXTENSIONS,
  LEGACY_STATUS_LABELS,
  LEGACY_STATUS_TONES,
  legacyApi,
  validateLegacyFile,
} from '@/lib/legacy'
import type { LegacyDocumentSummary } from '@/types/legacy'

interface LegacyCertificateSectionProps {
  officerId: string
  canWrite: boolean
}

const ACCEPT_ATTRIBUTE = LEGACY_ACCEPTED_EXTENSIONS.map(
  (extension) => `.${extension}`,
).join(',')

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError
    ? error.message
    : error instanceof Error
      ? error.message
      : fallback
}

export function LegacyCertificateSection({
  officerId,
  canWrite,
}: LegacyCertificateSectionProps) {
  const [documents, setDocuments] = useState<LegacyDocumentSummary[] | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadToken, setReloadToken] = useState(0)

  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [reviewId, setReviewId] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError(null)
    legacyApi
      .list(
        { officer_id: officerId, page_size: 20 },
        controller.signal,
      )
      .then((response) => setDocuments(response.items))
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setError(
          errorMessage(
            requestError,
            'Legacy certificate imports could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [officerId, reloadToken])

  async function handleFileChange(file: File | undefined) {
    if (!file || uploading) {
      return
    }
    const validationError = validateLegacyFile(file)
    if (validationError) {
      setUploadError(validationError)
      return
    }
    setUploading(true)
    setUploadError(null)
    try {
      const created = await legacyApi.upload(officerId, file)
      setReloadToken((token) => token + 1)
      setReviewId(created.id)
    } catch (requestError) {
      setUploadError(
        errorMessage(
          requestError,
          'The certificate could not be uploaded for OCR.',
        ),
      )
    } finally {
      setUploading(false)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const pendingCount =
    documents?.filter((document) => document.status === 'pending_review').length ?? 0

  return (
    <section className="ocms-card overflow-hidden" aria-labelledby="legacy-certificates">
      <div
        id="legacy-certificates"
        className="flex flex-wrap items-center justify-between gap-3 border-b border-cream-200 px-5 py-4"
      >
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-cream-100 text-forest-700">
            <ScanText className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-forest-900">
              Legacy certificates
            </h2>
            <p className="text-[11px] text-ink-500">
              Scanned historical certificates, OCR drafts, and review status
              {pendingCount > 0 ? ` · ${pendingCount} awaiting verification` : ''}
            </p>
          </div>
        </div>
        {canWrite ? (
          <div>
            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPT_ATTRIBUTE}
              className="sr-only"
              id="legacy-certificate-upload"
              onChange={(event) => {
                void handleFileChange(event.target.files?.[0])
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              className="ocms-btn-primary px-3 py-1.5 text-xs"
            >
              {uploading ? (
                <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              ) : (
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              Upload certificate
            </button>
          </div>
        ) : null}
      </div>

      {uploadError ? (
        <div
          role="alert"
          className="mx-5 mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-[11px] leading-4 text-red-800"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          {uploadError}
        </div>
      ) : null}

      {error ? (
        <div className="px-5 py-8 text-center" role="alert">
          <p className="text-xs text-ink-600">{error}</p>
          <button
            type="button"
            onClick={() => setReloadToken((token) => token + 1)}
            className="ocms-btn-secondary mt-3 px-3 py-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry
          </button>
        </div>
      ) : loading && documents === null ? (
        <p
          role="status"
          className="flex items-center justify-center gap-2 px-5 py-8 text-xs text-ink-500"
        >
          <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          Loading legacy certificates…
        </p>
      ) : documents && documents.length > 0 ? (
        <ul className="divide-y divide-cream-200">
          {documents.map((document) => (
            <li
              key={document.id}
              className="flex flex-wrap items-start justify-between gap-3 px-5 py-3"
            >
              <div className="flex min-w-0 flex-1 items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-cream-100 text-forest-700">
                  <FileImage className="h-4 w-4" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate text-xs font-semibold text-forest-900">
                      {document.original_filename}
                    </p>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${LEGACY_STATUS_TONES[document.status]}`}
                    >
                      {LEGACY_STATUS_LABELS[document.status]}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-ink-500">
                    {document.matched_course
                      ? `${document.matched_course.code} — ${document.matched_course.title}`
                      : document.parsed_course_title ?? 'Course not detected'}
                    {document.match_confidence !== null
                      ? ` · ${Math.round(document.match_confidence * 100)}% match`
                      : ''}
                  </p>
                  <p className="text-[11px] text-ink-500">
                    Uploaded {formatDateTime(document.created_at)}
                    {document.reviewed_at
                      ? ` · reviewed ${formatDateTime(document.reviewed_at)}`
                      : ''}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setReviewId(document.id)}
                className="ocms-btn-secondary px-3 py-1.5 text-xs"
              >
                {document.status === 'pending_review' && canWrite
                  ? 'Verify draft'
                  : 'View'}
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          compact
          icon={FileImage}
          title="No legacy certificates imported"
          description={
            canWrite
              ? 'Upload a scanned certificate image. The OCR draft stays here until an administrator verifies it against the scan.'
              : 'Scanned certificates uploaded by administrators will appear here for verification.'
          }
        />
      )}

      {reviewId ? (
        <LegacyDocumentDialog
          documentId={reviewId}
          canWrite={canWrite}
          onClose={() => setReviewId(null)}
          onChanged={() => {
            setReviewId(null)
            setReloadToken((token) => token + 1)
          }}
        />
      ) : null}
    </section>
  )
}
