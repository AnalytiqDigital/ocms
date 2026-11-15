import { useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  LoaderCircle,
  UploadCloud,
  X,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { apiUrl, ApiError } from '@/lib/api'
import { formatFileSize } from '@/lib/format'
import { personnelApi } from '@/lib/personnel'
import type { CsvImportResult } from '@/types/personnel'

const MAX_FILE_BYTES = 2 * 1024 * 1024

interface ImportOfficersDialogProps {
  onClose: () => void
  onImported: (result: CsvImportResult) => void
}

function validateFile(file: File): string | null {
  if (!file.name.toLowerCase().endsWith('.csv')) {
    return 'Select a file with the .csv extension.'
  }
  if (file.size === 0) {
    return 'The selected CSV file is empty.'
  }
  if (file.size > MAX_FILE_BYTES) {
    return 'CSV files must be 2 MB or smaller.'
  }
  return null
}

export function ImportOfficersDialog({
  onClose,
  onImported,
}: ImportOfficersDialogProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<CsvImportResult | null>(null)
  const [uploading, setUploading] = useState(false)

  function chooseFile(selected: File | null) {
    setError(null)
    setResult(null)
    if (selected === null) {
      setFile(null)
      return
    }
    const validationError = validateFile(selected)
    if (validationError) {
      setError(validationError)
      setFile(null)
      return
    }
    setFile(selected)
  }

  function handleInputChange(event: ChangeEvent<HTMLInputElement>) {
    chooseFile(event.target.files?.[0] ?? null)
    event.target.value = ''
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    setIsDragging(false)
    chooseFile(event.dataTransfer.files?.[0] ?? null)
  }

  async function handleImport() {
    if (!file) {
      return
    }
    setError(null)
    setUploading(true)
    try {
      const importResult = await personnelApi.importCsv(file)
      setResult(importResult)
      onImported(importResult)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The CSV file could not be imported. Please try again.',
      )
    } finally {
      setUploading(false)
    }
  }

  const hasErrors = Boolean(result && result.failed > 0)

  return (
    <Modal
      title="Import officers from CSV"
      eyebrow="Personnel registry"
      description="Onboard multiple officers in one operation. Valid rows are committed together; rejected rows are reported individually."
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <a
            href={apiUrl('/officers/import/template')}
            download
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest-700 transition-colors hover:text-gold-600"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Download CSV template
          </a>
          <div className="flex justify-end gap-2">
            {result ? (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setResult(null)
                    setFile(null)
                    setError(null)
                  }}
                  className="ocms-btn-secondary"
                >
                  Import another file
                </button>
                <button type="button" onClick={onClose} className="ocms-btn-primary">
                  Done
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  onClick={onClose}
                  className="ocms-btn-secondary"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={() => {
                    void handleImport()
                  }}
                  disabled={!file || uploading}
                  className="ocms-btn-primary"
                >
                  {uploading ? (
                    <LoaderCircle
                      className="h-4 w-4 animate-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <UploadCloud className="h-4 w-4" aria-hidden="true" />
                  )}
                  {uploading ? 'Importing…' : 'Import officers'}
                </button>
              </>
            )}
          </div>
        </div>
      }
    >
      <div className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
          >
            {error}
          </div>
        ) : null}

        {result ? (
          <>
            <div
              className={`flex items-start gap-3 rounded-lg border px-4 py-3 ${
                hasErrors
                  ? 'border-amber-200 bg-amber-50 text-amber-900'
                  : 'border-emerald-200 bg-emerald-50 text-emerald-800'
              }`}
              role="status"
            >
              {hasErrors ? (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              ) : (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              )}
              <div className="text-xs leading-5">
                <p className="font-semibold">
                  {result.created > 0
                    ? `${result.created} officer${result.created === 1 ? '' : 's'} imported.`
                    : 'No officers were imported.'}
                </p>
                <p className="mt-0.5">
                  {result.failed > 0
                    ? `${result.failed} of ${result.total_rows} rows were rejected. Correct them in the CSV and import the rejected rows again.`
                    : `All ${result.total_rows} rows were accepted into the registry.`}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              {[
                { label: 'Rows read', value: result.total_rows },
                { label: 'Created', value: result.created },
                { label: 'Rejected', value: result.failed },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-3 text-center"
                >
                  <p className="font-display text-2xl font-semibold leading-none text-forest-900">
                    {stat.value}
                  </p>
                  <p className="mt-1 text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
                    {stat.label}
                  </p>
                </div>
              ))}
            </div>

            {result.errors.length > 0 ? (
              <div className="overflow-hidden rounded-lg border border-cream-200">
                <div className="border-b border-cream-200 bg-cream-50/70 px-3 py-2">
                  <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                    Rejected rows
                  </p>
                </div>
                <ul className="max-h-64 divide-y divide-cream-200 overflow-y-auto">
                  {result.errors.map((rowError, index) => (
                    <li
                      key={`${rowError.row}-${index}`}
                      className="flex items-start gap-3 px-3 py-2.5 text-xs"
                    >
                      <span className="w-12 shrink-0 font-mono text-[10px] font-semibold uppercase text-ink-500">
                        Row {rowError.row}
                      </span>
                      <span className="flex-1 leading-5 text-red-800">
                        {rowError.message}
                        {rowError.service_number ? (
                          <span className="ml-1 font-mono text-[10px] text-ink-500">
                            ({rowError.service_number})
                          </span>
                        ) : null}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </>
        ) : (
          <>
            <div
              onDragOver={(event) => {
                event.preventDefault()
                setIsDragging(true)
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={`flex flex-col items-center rounded-xl border-2 border-dashed px-5 py-8 text-center transition-colors ${
                isDragging
                  ? 'border-gold-500 bg-gold-200/30'
                  : 'border-cream-300 bg-cream-50/50'
              }`}
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-full border border-cream-200 bg-white text-forest-700">
                <UploadCloud className="h-5 w-5" aria-hidden="true" />
              </div>
              <p className="mt-3 text-sm font-semibold text-forest-900">
                Drop a CSV file here
              </p>
              <p className="mt-1 text-xs text-ink-500">
                UTF-8 CSV up to 2 MB and 500 officer rows.
              </p>
              <button
                type="button"
                onClick={() => inputRef.current?.click()}
                className="ocms-btn-secondary mt-4"
              >
                <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                Browse files
              </button>
              <input
                ref={inputRef}
                type="file"
                accept=".csv,text/csv"
                onChange={handleInputChange}
                className="sr-only"
                aria-label="Select CSV file"
              />
            </div>

            {file ? (
              <div className="flex items-center gap-3 rounded-lg border border-cream-200 bg-white px-3 py-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-forest-800 text-gold-400">
                  <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-semibold text-forest-900">
                    {file.name}
                  </p>
                  <p className="text-[11px] text-ink-500">
                    {formatFileSize(file.size)}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setFile(null)}
                  className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-red-50 hover:text-red-700"
                  aria-label="Remove selected file"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
              </div>
            ) : null}

            <div className="rounded-lg border border-cream-200 bg-cream-50/60 px-4 py-3 text-[11px] leading-5 text-ink-600">
              <p className="font-semibold text-forest-900">Before importing</p>
              <ul className="mt-1 list-disc space-y-1 pl-4">
                <li>
                  Required columns: service number, first name, last name, rank,
                  and corps.
                </li>
                <li>
                  Rank and corps values may use their code, title, or
                  abbreviation. The optional officer type column accepts a code
                  or name such as REG or Regular Combatant.
                </li>
                <li>
                  Dates use YYYY-MM-DD. Duplicate service numbers or emails are
                  rejected.
                </li>
              </ul>
            </div>
          </>
        )}
      </div>
    </Modal>
  )
}
