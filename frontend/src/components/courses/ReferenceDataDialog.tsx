import { useState, type FormEvent } from 'react'
import { CheckCircle2, FolderPlus, LoaderCircle, Plus, UserCog } from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import { courseApi } from '@/lib/courses'

type ReferenceTab = 'category' | 'officer_type'

interface ReferenceDataDialogProps {
  tabs?: ReferenceTab[]
  onClose: () => void
  onCreated: () => void
}

const TAB_LABELS: Record<ReferenceTab, string> = {
  category: 'Course categories',
  officer_type: 'Officer types',
}

export function ReferenceDataDialog({
  tabs = ['category', 'officer_type'],
  onClose,
  onCreated,
}: ReferenceDataDialogProps) {
  const availableTabs = tabs.length > 0 ? tabs : (['category'] as ReferenceTab[])
  const [tab, setTab] = useState<ReferenceTab>(availableTabs[0] ?? 'category')
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const isCategory = tab === 'category'
  const maxCodeLength = isCategory ? 30 : 20

  function switchTab(next: ReferenceTab) {
    setTab(next)
    setCode('')
    setName('')
    setDescription('')
    setError(null)
    setSuccess(null)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setSuccess(null)

    const normalizedCode = code.trim().toUpperCase()
    if (!new RegExp(`^[A-Z0-9][A-Z0-9-]{1,${maxCodeLength - 1}}$`).test(normalizedCode)) {
      setError(
        `${isCategory ? 'Category' : 'Officer type'} code must be 2–${maxCodeLength} characters using letters, digits, or hyphens.`,
      )
      return
    }
    if (name.trim().length < 2) {
      setError(
        `${isCategory ? 'Category' : 'Officer type'} name must be at least 2 characters.`,
      )
      return
    }

    setSaving(true)
    try {
      if (isCategory) {
        await courseApi.createCategory({
          code: normalizedCode,
          name: name.trim(),
          description: description.trim(),
        })
      } else {
        await courseApi.createOfficerType({
          code: normalizedCode,
          name: name.trim(),
          description: description.trim(),
        })
      }
      setSuccess(
        `${isCategory ? 'Course category' : 'Officer type'} "${name.trim()}" created.`,
      )
      setCode('')
      setName('')
      setDescription('')
      onCreated()
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The reference record could not be created.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Reference data"
      eyebrow="Course catalogue"
      description="Add the categories and officer types used to classify courses and personnel."
      width="lg"
      onClose={onClose}
      footer={
        <div className="flex justify-end">
          <button type="button" onClick={onClose} className="ocms-btn-secondary">
            Close
          </button>
        </div>
      }
    >
      {availableTabs.length > 1 ? (
        <div
          role="tablist"
          aria-label="Reference data type"
          className="mb-4 flex gap-1 rounded-xl border border-cream-200 bg-cream-50/70 p-1"
        >
          {availableTabs.map((entry) => (
            <button
              key={entry}
              type="button"
              role="tab"
              aria-selected={tab === entry}
              onClick={() => switchTab(entry)}
              className={`flex flex-1 items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-colors ${
                tab === entry
                  ? 'bg-white text-forest-900 shadow-sm ring-1 ring-cream-200'
                  : 'text-ink-500 hover:text-forest-800'
              }`}
            >
              {entry === 'category' ? (
                <FolderPlus className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <UserCog className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {TAB_LABELS[entry]}
            </button>
          ))}
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
          >
            {error}
          </div>
        ) : null}
        {success ? (
          <div
            role="status"
            className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs leading-5 text-emerald-800"
          >
            <CheckCircle2
              className="mt-0.5 h-4 w-4 shrink-0"
              aria-hidden="true"
            />
            <p>{success}</p>
          </div>
        ) : null}

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="reference-code" className="ocms-label">
              Code <span className="text-red-600">*</span>
            </label>
            <input
              id="reference-code"
              value={code}
              onChange={(event) => setCode(event.target.value.toUpperCase())}
              className="ocms-input font-mono uppercase"
              maxLength={maxCodeLength}
              placeholder={isCategory ? 'e.g. STAFF' : 'e.g. REG'}
              required
            />
          </div>
          <div>
            <label htmlFor="reference-name" className="ocms-label">
              Name <span className="text-red-600">*</span>
            </label>
            <input
              id="reference-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="ocms-input"
              maxLength={isCategory ? 120 : 100}
              placeholder={
                isCategory
                  ? 'e.g. Staff College Courses'
                  : 'e.g. Regular Combatant'
              }
              required
            />
          </div>
          <div className="sm:col-span-2">
            <label htmlFor="reference-description" className="ocms-label">
              Description
            </label>
            <textarea
              id="reference-description"
              rows={3}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              className="ocms-input resize-y"
              maxLength={2000}
              placeholder={
                isCategory
                  ? 'What courses belong to this category?'
                  : 'How is this officer type commissioned or enlisted?'
              }
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="ocms-btn-primary">
            {saving ? (
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Plus className="h-4 w-4" aria-hidden="true" />
            )}
            Add {isCategory ? 'category' : 'officer type'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
