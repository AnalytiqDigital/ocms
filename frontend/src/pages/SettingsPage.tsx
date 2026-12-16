import { useEffect, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  CheckCircle2,
  Clock3,
  Mail,
  Plus,
  Save,
  Send,
  Trash2,
} from 'lucide-react'

import { PageHeader } from '@/components/PageHeader'
import { useAuth } from '@/context/AuthContext'
import { settingsApi } from '@/lib/settings'
import type { FeedbackQuestion } from '@/types/assessment'
import type { SMTPStatus, SystemSettings } from '@/types/settings'

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

export function SettingsPage() {
  const { user } = useAuth()
  const canManage = user?.permissions.includes('settings:manage') ?? false
  const [settings, setSettings] = useState<SystemSettings | null>(null)
  const [smtp, setSmtp] = useState<SMTPStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saveNotice, setSaveNotice] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [recipient, setRecipient] = useState('')
  const [smtpBusy, setSmtpBusy] = useState(false)
  const [smtpError, setSmtpError] = useState<string | null>(null)
  const [smtpNotice, setSmtpNotice] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setLoadError(null)
    Promise.all([
      settingsApi.get(controller.signal),
      settingsApi.smtpStatus(controller.signal),
    ])
      .then(([settingsResponse, smtpResponse]) => {
        setSettings(settingsResponse)
        setSmtp(smtpResponse)
      })
      .catch((error: unknown) => {
        if (isAbortError(error)) return
        setLoadError(errorMessage(error, 'Settings could not be loaded.'))
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [])

  function updateQuestion(
    questionId: string,
    patch: Partial<FeedbackQuestion>,
  ) {
    setSettings((current) =>
      current
        ? {
            ...current,
            feedback_default_questions: current.feedback_default_questions.map(
              (question) =>
                question.id === questionId ? { ...question, ...patch } : question,
            ),
          }
        : current,
    )
  }

  function addQuestion() {
    const question: FeedbackQuestion = {
      id: `custom-${Date.now()}`,
      prompt: '',
      type: 'text',
      required: false,
      scale_min: 1,
      scale_max: 5,
      options: [],
    }
    setSettings((current) =>
      current
        ? {
            ...current,
            feedback_default_questions: [
              ...current.feedback_default_questions,
              question,
            ],
          }
        : current,
    )
  }

  function removeQuestion(questionId: string) {
    setSettings((current) =>
      current
        ? {
            ...current,
            feedback_default_questions: current.feedback_default_questions.filter(
              (question) => question.id !== questionId,
            ),
          }
        : current,
    )
  }

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!settings) return
    setSaving(true)
    setSaveError(null)
    setSaveNotice(null)
    try {
      const saved = await settingsApi.update({
        organization_name: settings.organization_name,
        contact_email: settings.contact_email?.trim() || null,
        contact_phone: settings.contact_phone?.trim() || null,
        feedback_link_expire_hours: settings.feedback_link_expire_hours,
        feedback_default_instructions: settings.feedback_default_instructions,
        feedback_default_questions: settings.feedback_default_questions,
      })
      setSettings(saved)
      setSaveNotice('Settings saved. Existing course questionnaires are unchanged.')
    } catch (error) {
      setSaveError(errorMessage(error, 'Settings could not be saved.'))
    } finally {
      setSaving(false)
    }
  }

  async function sendTestEmail(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSmtpBusy(true)
    setSmtpError(null)
    setSmtpNotice(null)
    try {
      const response = await settingsApi.sendSmtpTest(recipient.trim())
      setSmtpNotice(response.message)
    } catch (error) {
      setSmtpError(errorMessage(error, 'The SMTP test email could not be sent.'))
    } finally {
      setSmtpBusy(false)
    }
  }

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="System"
        title="Settings"
        description="Manage organization details and defaults for new course feedback requests."
      />

      {loadError ? (
        <div
          className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          <AlertCircle aria-hidden="true" className="mt-0.5 size-5 shrink-0" />
          <p>{loadError}</p>
        </div>
      ) : null}

      {loading ? (
        <div className="rounded-2xl border border-ink-100 bg-white p-8 text-sm text-ink-600">
          Loading settings...
        </div>
      ) : settings ? (
        <>
          <form className="space-y-6" onSubmit={saveSettings}>
            <section className="ocms-card space-y-5 p-6">
              <div>
                <h2 className="font-display text-xl font-semibold text-forest-900">
                  Organization
                </h2>
                <p className="mt-1 text-sm text-ink-600">
                  Contact details for the organization using OCMS.
                </p>
              </div>

              <div className="grid gap-5 md:grid-cols-2">
                <label className="space-y-1.5 text-sm font-medium text-ink-800">
                  Organization name
                  <input
                    className="ocms-input w-full"
                    maxLength={200}
                    minLength={2}
                    required
                    disabled={!canManage}
                    value={settings.organization_name}
                    onChange={(event) =>
                      setSettings({
                        ...settings,
                        organization_name: event.target.value,
                      })
                    }
                  />
                </label>
                <label className="space-y-1.5 text-sm font-medium text-ink-800">
                  Contact email
                  <input
                    className="ocms-input w-full"
                    type="email"
                    maxLength={254}
                    disabled={!canManage}
                    value={settings.contact_email ?? ''}
                    onChange={(event) =>
                      setSettings({
                        ...settings,
                        contact_email: event.target.value || null,
                      })
                    }
                  />
                </label>
                <label className="space-y-1.5 text-sm font-medium text-ink-800">
                  Contact phone
                  <input
                    className="ocms-input w-full"
                    type="tel"
                    maxLength={50}
                    disabled={!canManage}
                    value={settings.contact_phone ?? ''}
                    onChange={(event) =>
                      setSettings({
                        ...settings,
                        contact_phone: event.target.value || null,
                      })
                    }
                  />
                </label>
                <div className="space-y-1.5 text-sm">
                  <span className="font-medium text-ink-800">Business timezone</span>
                  <div className="flex min-h-11 items-center gap-2 rounded-lg border border-ink-200 bg-ink-50 px-3 text-ink-700">
                    <Clock3 aria-hidden="true" className="size-4 text-ink-500" />
                    <span>{settings.business_timezone}</span>
                    <span className="ml-auto text-xs text-ink-500">Read-only</span>
                  </div>
                  <p className="text-xs leading-5 text-ink-500">
                    Timezone is deployment-managed because it affects course and
                    personnel date calculations.
                  </p>
                </div>
              </div>
            </section>

            <section className="ocms-card space-y-5 p-6">
              <div>
                <h2 className="font-display text-xl font-semibold text-forest-900">
                  Feedback defaults
                </h2>
                <p className="mt-1 text-sm text-ink-600">
                  These values are used when a course gets its first feedback
                  questionnaire. Published course questionnaires are not changed.
                </p>
              </div>

              <div className="grid gap-5 md:grid-cols-2">
                <label className="max-w-xs space-y-1.5 text-sm font-medium text-ink-800">
                  Feedback link expiry (hours)
                  <input
                    className="ocms-input w-full"
                    type="number"
                    min={1}
                    max={720}
                    required
                    disabled={!canManage}
                    value={settings.feedback_link_expire_hours}
                    onChange={(event) =>
                      setSettings({
                        ...settings,
                        feedback_link_expire_hours: Number(event.target.value),
                      })
                    }
                  />
                  <span className="block text-xs font-normal text-ink-500">
                    Choose between 1 and 720 hours.
                  </span>
                </label>
                <label className="space-y-1.5 text-sm font-medium text-ink-800">
                  Participant instructions
                  <textarea
                    className="ocms-input min-h-28 w-full resize-y"
                    maxLength={2000}
                    disabled={!canManage}
                    value={settings.feedback_default_instructions}
                    onChange={(event) =>
                      setSettings({
                        ...settings,
                        feedback_default_instructions: event.target.value,
                      })
                    }
                  />
                </label>
              </div>

              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="font-semibold text-forest-900">
                    Default questions ({settings.feedback_default_questions.length})
                  </h3>
                  {canManage ? (
                    <button
                      className="ocms-btn-secondary"
                      type="button"
                      onClick={addQuestion}
                    >
                      <Plus aria-hidden="true" className="size-4" />
                      Add text question
                    </button>
                  ) : null}
                </div>

                {settings.feedback_default_questions.map((question, index) => (
                  <div
                    className="grid gap-3 rounded-xl border border-ink-100 bg-ink-50/50 p-4 md:grid-cols-[minmax(0,1fr)_auto_auto]"
                    key={question.id}
                  >
                    <label className="space-y-1.5 text-sm font-medium text-ink-800">
                      Question {index + 1}
                      <textarea
                        className="ocms-input min-h-20 w-full resize-y"
                        minLength={5}
                        maxLength={300}
                        required
                        disabled={!canManage}
                        value={question.prompt}
                        onChange={(event) =>
                          updateQuestion(question.id, { prompt: event.target.value })
                        }
                      />
                      <span className="text-xs font-normal capitalize text-ink-500">
                        {question.type} question
                      </span>
                    </label>
                    <label className="flex items-center gap-2 self-start pt-7 text-sm text-ink-700">
                      <input
                        type="checkbox"
                        disabled={!canManage}
                        checked={question.required}
                        onChange={(event) =>
                          updateQuestion(question.id, {
                            required: event.target.checked,
                          })
                        }
                      />
                      Required
                    </label>
                    {canManage ? (
                      <button
                        aria-label={`Remove question ${index + 1}`}
                        className="self-start rounded-lg p-2 text-ink-500 hover:bg-red-50 hover:text-red-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-forest-700"
                        type="button"
                        disabled={settings.feedback_default_questions.length <= 1}
                        onClick={() => removeQuestion(question.id)}
                      >
                        <Trash2 aria-hidden="true" className="size-4" />
                      </button>
                    ) : null}
                  </div>
                ))}
              </div>
            </section>

            {saveError ? (
              <div className="flex items-start gap-2 text-sm text-red-700" role="alert">
                <AlertCircle aria-hidden="true" className="size-5 shrink-0" />
                <p>{saveError}</p>
              </div>
            ) : null}
            {saveNotice ? (
              <div className="flex items-start gap-2 text-sm text-green-800" role="status">
                <CheckCircle2 aria-hidden="true" className="size-5 shrink-0" />
                <p>{saveNotice}</p>
              </div>
            ) : null}
            {canManage ? (
              <button
                className="ocms-btn-primary"
                type="submit"
                disabled={saving}
              >
                <Save aria-hidden="true" className="size-4" />
                {saving ? 'Saving…' : 'Save settings'}
              </button>
            ) : (
              <p className="text-sm text-ink-600">
                You have view-only access. A System Administrator can change these
                settings.
              </p>
            )}
          </form>

          <section className="ocms-card space-y-5 p-6">
            <div>
              <h2 className="font-display text-xl font-semibold text-forest-900">
                SMTP email
              </h2>
              <p className="mt-1 text-sm text-ink-600">
                Credentials are stored in deployment environment variables and
                are never shown here.
              </p>
            </div>

            {smtp ? (
              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl bg-ink-50 p-4 text-sm">
                <span
                  className={
                    smtp.configured
                      ? 'font-semibold text-green-800'
                      : 'font-semibold text-amber-800'
                  }
                >
                  {smtp.configured ? 'Configured' : 'Not configured'}
                </span>
                {smtp.host ? <span>Server: {smtp.host}:{smtp.port}</span> : null}
                {smtp.sender_email ? <span>Sender: {smtp.sender_email}</span> : null}
                <span>Security: {smtp.security}</span>
              </div>
            ) : null}
            {smtp && !smtp.configured ? (
              <p className="text-sm text-ink-600">
                Add the missing variables in the deployment environment:{' '}
                <span className="font-medium">
                  {smtp.missing_variables.join(', ')}
                </span>
                . Redeploy to apply them.
              </p>
            ) : null}

            <form
              className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto]"
              onSubmit={sendTestEmail}
            >
              <label className="space-y-1.5 text-sm font-medium text-ink-800">
                Test recipient
                <span className="flex items-center gap-2">
                  <Mail aria-hidden="true" className="size-4 text-ink-500" />
                  <input
                    className="ocms-input w-full"
                    autoComplete="email"
                    type="email"
                    required
                    disabled={!canManage || !smtp?.configured || smtpBusy}
                    value={recipient}
                    onChange={(event) => setRecipient(event.target.value)}
                  />
                </span>
              </label>
              <button
                className="ocms-btn-secondary self-end"
                type="submit"
                disabled={!canManage || !smtp?.configured || smtpBusy}
              >
                <Send aria-hidden="true" className="size-4" />
                {smtpBusy ? 'Sending…' : 'Send test email'}
              </button>
            </form>
            {smtpError ? (
              <p className="text-sm text-red-700" role="alert">{smtpError}</p>
            ) : null}
            {smtpNotice ? (
              <p className="text-sm text-green-800" role="status">{smtpNotice}</p>
            ) : null}
          </section>
        </>
      ) : null}
    </div>
  )
}
