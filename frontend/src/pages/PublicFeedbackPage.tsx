import { useEffect, useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import {
  AlertCircle,
  CheckCircle2,
  LoaderCircle,
  LockKeyhole,
  Send,
  ShieldCheck,
  TimerOff,
} from 'lucide-react'

import { BrandMark } from '@/components/BrandMark'
import { ApiError } from '@/lib/api'
import { publicFeedbackApi } from '@/lib/assessment'
import { formatDateTime } from '@/lib/format'
import type {
  FeedbackQuestion,
  PublicFeedbackAnswer,
  PublicFeedbackForm,
  PublicFeedbackReceipt,
} from '@/types/assessment'

type QuestionAnswer = {
  rating?: number
  text?: string
  choice?: string
}

type AnswerState = Record<string, QuestionAnswer>

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function validateAnswers(
  questions: FeedbackQuestion[],
  answers: AnswerState,
): Record<string, string> {
  const errors: Record<string, string> = {}
  for (const question of questions) {
    if (!question.required) continue
    const answer = answers[question.id] ?? {}
    if (question.type === 'rating' && answer.rating === undefined) {
      errors[question.id] = 'Select a rating to continue.'
    } else if (question.type === 'choice' && !answer.choice) {
      errors[question.id] = 'Choose one of the listed options.'
    } else if (question.type === 'text' && !(answer.text ?? '').trim()) {
      errors[question.id] = 'Enter a response to continue.'
    }
  }
  return errors
}

export function PublicFeedbackPage() {
  const { token = '' } = useParams<{ token: string }>()

  const [form, setForm] = useState<PublicFeedbackForm | null>(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<{
    message: string
    status: number
  } | null>(null)
  const [attempt, setAttempt] = useState(0)

  const [answers, setAnswers] = useState<AnswerState>({})
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [receipt, setReceipt] = useState<PublicFeedbackReceipt | null>(null)

  useEffect(() => {
    if (!token) {
      setLoading(false)
      setLoadError({
        message: 'This feedback link is not valid.',
        status: 404,
      })
      return
    }
    const controller = new AbortController()
    setLoading(true)
    setLoadError(null)
    publicFeedbackApi
      .get(token, controller.signal)
      .then((response) => {
        setForm(response)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        if (requestError instanceof ApiError) {
          setLoadError({
            message: requestError.message,
            status: requestError.status,
          })
          return
        }
        setLoadError({
          message:
            'The questionnaire could not be loaded. Please try the link again.',
          status: 0,
        })
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [token, attempt])

  function updateAnswer(questionId: string, patch: QuestionAnswer) {
    setAnswers((current) => ({
      ...current,
      [questionId]: { ...current[questionId], ...patch },
    }))
    setErrors((current) => {
      if (!(questionId in current)) {
        return current
      }
      const next = { ...current }
      delete next[questionId]
      return next
    })
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!form) return

    const nextErrors = validateAnswers(form.questions, answers)
    setErrors(nextErrors)
    setSubmitError(null)
    if (Object.keys(nextErrors).length > 0) {
      const firstId = Object.keys(nextErrors)[0]
      document.getElementById(`question-${firstId}`)?.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      })
      return
    }

    const payload: PublicFeedbackAnswer[] = []
    for (const question of form.questions) {
      const answer = answers[question.id] ?? {}
      if (question.type === 'rating' && answer.rating !== undefined) {
        payload.push({ question_id: question.id, rating: answer.rating })
      } else if (question.type === 'choice' && answer.choice) {
        payload.push({ question_id: question.id, choice: answer.choice })
      } else if (question.type === 'text') {
        const text = (answer.text ?? '').trim()
        if (text) {
          payload.push({ question_id: question.id, text })
        }
      }
    }

    setSubmitting(true)
    try {
      const result = await publicFeedbackApi.submit(token, payload)
      setReceipt(result)
    } catch (requestError) {
      setSubmitError(
        requestError instanceof ApiError
          ? requestError.message
          : 'Your feedback could not be submitted. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-svh bg-cream-50">
      <header className="border-b border-cream-200 bg-forest-950">
        <div className="mx-auto flex max-w-4xl items-center gap-3 px-5 py-4">
          <BrandMark className="h-10 w-10" />
          <div>
            <p className="font-display text-base font-semibold uppercase tracking-[0.16em] text-cream-50">
              Nigerian Army
            </p>
            <p className="text-[10px] font-medium uppercase tracking-[0.2em] text-gold-400">
              Officers Courses Management
            </p>
          </div>
          <span className="ml-auto hidden items-center gap-1.5 rounded-full border border-gold-500/40 bg-forest-900 px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-gold-300 sm:inline-flex">
            <LockKeyhole className="h-3 w-3" aria-hidden="true" />
            Secure participant link
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-5 py-8 sm:py-10">
        {loading ? (
          <div
            className="ocms-card flex items-center justify-center gap-2 px-6 py-16 text-sm text-ink-500"
            role="status"
          >
            <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
            Loading your questionnaire…
          </div>
        ) : loadError ? (
          <div className="ocms-card px-6 py-14 text-center" role="alert">
            <div
              className={`mx-auto flex h-14 w-14 items-center justify-center rounded-full ${
                loadError.status === 410
                  ? 'bg-amber-50 text-amber-700'
                  : 'bg-red-50 text-red-700'
              }`}
            >
              {loadError.status === 410 ? (
                <TimerOff className="h-6 w-6" aria-hidden="true" />
              ) : (
                <AlertCircle className="h-6 w-6" aria-hidden="true" />
              )}
            </div>
            <h1 className="mt-4 text-lg font-semibold text-forest-900">
              {loadError.status === 410
                ? 'This link can no longer be used'
                : 'We could not open this link'}
            </h1>
            <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-ink-600">
              {loadError.message}
            </p>
            <p className="mx-auto mt-4 max-w-md text-xs leading-5 text-ink-500">
              Feedback links are personal, single-use, and time-limited. Contact
              your course administrator if you need a new link.
            </p>
            {loadError.status !== 404 && loadError.status !== 410 ? (
              <button
                type="button"
                onClick={() => setAttempt((value) => value + 1)}
                className="ocms-btn-secondary mt-5"
              >
                Try again
              </button>
            ) : null}
          </div>
        ) : receipt ? (
          <div className="ocms-card px-6 py-14 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-50 text-emerald-700">
              <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
            </div>
            <h1 className="mt-4 text-lg font-semibold text-forest-900">
              Feedback submitted
            </h1>
            <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-ink-600">
              {receipt.message}
            </p>
            <p className="mt-4 text-xs text-ink-500">
              Received {formatDateTime(receipt.submitted_at)} · This link has now
              been used and cannot be opened again.
            </p>
          </div>
        ) : form ? (
          <div className="space-y-5">
            <section className="ocms-card overflow-hidden">
              <div className="border-b border-cream-200 bg-gradient-to-r from-forest-950 to-forest-800 px-6 py-5 text-cream-50">
                <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-gold-400">
                  Course evaluation
                </p>
                <h1 className="mt-1 font-display text-2xl font-semibold uppercase tracking-[0.04em]">
                  {form.template_title}
                </h1>
                <p className="mt-1.5 text-sm text-cream-100/90">
                  {form.course_code} — {form.course_title}
                </p>
              </div>
              <div className="space-y-3 px-6 py-5">
                <p className="text-sm leading-6 text-ink-700">
                  {form.instructions}
                </p>
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-ink-500">
                  <span className="inline-flex items-center gap-1">
                    <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Addressed to {form.officer_name}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <LockKeyhole className="h-3.5 w-3.5" aria-hidden="true" />
                    Single use · Expires {formatDateTime(form.expires_at)}
                  </span>
                </div>
              </div>
            </section>

            <form className="space-y-4" onSubmit={handleSubmit} noValidate>
              {form.questions.map((question, index) => (
                <section
                  key={question.id}
                  id={`question-${question.id}`}
                  className="ocms-card px-5 py-4"
                >
                  <div className="flex items-start gap-2">
                    <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-forest-800 text-[10px] font-semibold text-gold-300">
                      {index + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <h2 className="text-sm font-medium text-forest-900">
                        {question.prompt}
                        {question.required ? (
                          <span className="ml-1 text-red-600" aria-hidden="true">
                            *
                          </span>
                        ) : (
                          <span className="ml-1.5 text-[10px] font-normal uppercase tracking-[0.08em] text-ink-500">
                            Optional
                          </span>
                        )}
                      </h2>

                      {question.type === 'rating' ? (
                        <RatingField
                          question={question}
                          value={answers[question.id]?.rating}
                          onChange={(rating) =>
                            updateAnswer(question.id, { rating })
                          }
                        />
                      ) : question.type === 'choice' ? (
                        <ChoiceField
                          question={question}
                          value={answers[question.id]?.choice}
                          onChange={(choice) =>
                            updateAnswer(question.id, { choice })
                          }
                        />
                      ) : (
                        <textarea
                          value={answers[question.id]?.text ?? ''}
                          onChange={(event) =>
                            updateAnswer(question.id, {
                              text: event.target.value,
                            })
                          }
                          rows={3}
                          maxLength={4000}
                          aria-label={question.prompt}
                          aria-invalid={Boolean(errors[question.id])}
                          aria-describedby={
                            errors[question.id]
                              ? `error-${question.id}`
                              : undefined
                          }
                          placeholder="Type your response…"
                          className={`ocms-input mt-2 resize-none ${
                            errors[question.id] ? 'ocms-input-invalid' : ''
                          }`}
                        />
                      )}

                      {errors[question.id] ? (
                        <p
                          id={`error-${question.id}`}
                          role="alert"
                          className="mt-1.5 text-[11px] font-medium text-red-700"
                        >
                          {errors[question.id]}
                        </p>
                      ) : null}
                    </div>
                  </div>
                </section>
              ))}

              {submitError ? (
                <p
                  role="alert"
                  className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800"
                >
                  {submitError}
                </p>
              ) : null}

              <div className="ocms-card flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-[11px] leading-5 text-ink-500">
                  Submitting consumes this link. Your responses go to course
                  administrators for review before publication.
                </p>
                <button
                  type="submit"
                  disabled={submitting}
                  className="ocms-btn-primary shrink-0"
                >
                  {submitting ? (
                    <LoaderCircle
                      className="h-4 w-4 animate-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <Send className="h-4 w-4" aria-hidden="true" />
                  )}
                  Submit feedback
                </button>
              </div>
            </form>
          </div>
        ) : null}
      </main>
    </div>
  )
}

interface RatingFieldProps {
  question: FeedbackQuestion
  value: number | undefined
  onChange: (value: number) => void
}

function RatingField({ question, value, onChange }: RatingFieldProps) {
  const low = question.scale_min || 1
  const high = question.scale_max || 5
  const options = Array.from({ length: high - low + 1 }, (_, i) => low + i)

  return (
    <div className="mt-2">
      <div
        role="radiogroup"
        aria-label={question.prompt}
        className="flex flex-wrap gap-1.5"
      >
        {options.map((option) => {
          const selected = value === option
          return (
            <button
              key={option}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => onChange(option)}
              className={`h-9 min-w-9 rounded-lg border px-2 text-sm font-semibold transition-colors ${
                selected
                  ? 'border-forest-800 bg-forest-800 text-cream-50'
                  : 'border-cream-300 bg-white text-ink-700 hover:border-gold-400'
              }`}
            >
              {option}
            </button>
          )
        })}
      </div>
      <p className="mt-1 text-[10px] text-ink-500">
        Scale {low} (lowest) to {high} (highest)
      </p>
    </div>
  )
}

interface ChoiceFieldProps {
  question: FeedbackQuestion
  value: string | undefined
  onChange: (value: string) => void
}

function ChoiceField({ question, value, onChange }: ChoiceFieldProps) {
  return (
    <div role="radiogroup" aria-label={question.prompt} className="mt-2 space-y-1.5">
      {question.options.map((option) => {
        const selected = value === option
        return (
          <label
            key={option}
            className={`flex cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2 text-xs transition-colors ${
              selected
                ? 'border-forest-700 bg-forest-800/5 text-forest-900'
                : 'border-cream-300 bg-white text-ink-700 hover:border-gold-400'
            }`}
          >
            <input
              type="radio"
              name={`choice-${question.id}`}
              value={option}
              checked={selected}
              onChange={() => onChange(option)}
              className="h-3.5 w-3.5 accent-forest-800"
            />
            {option}
          </label>
        )
      })}
    </div>
  )
}
