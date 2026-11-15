import { useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  BookMarked,
  LoaderCircle,
  Plus,
  Save,
  Trash2,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { Modal } from '@/components/Modal'
import { ApiError } from '@/lib/api'
import { gapsApi } from '@/lib/gaps'
import { personnelApi } from '@/lib/personnel'
import type { CareerRule, CareerRuleInput, GapCourseOption } from '@/types/gaps'
import type { Rank } from '@/types/personnel'

interface CareerRuleDialogProps {
  canManage: boolean
  onClose: () => void
  onSaved: () => void
}

interface DraftRule {
  rank_id: string
  course_id: string
  max_time_in_rank_months: number
  title: string
  rationale: string
  is_active: boolean
}

const DEFAULT_MONTHS = 24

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

function toDraft(rule: CareerRule): DraftRule {
  return {
    rank_id: rule.rank_id,
    course_id: rule.course_id,
    max_time_in_rank_months: rule.max_time_in_rank_months,
    title: rule.title,
    rationale: rule.rationale,
    is_active: rule.is_active,
  }
}

export function CareerRuleDialog({
  canManage,
  onClose,
  onSaved,
}: CareerRuleDialogProps) {
  const [rules, setRules] = useState<CareerRule[] | null>(null)
  const [ranks, setRanks] = useState<Rank[]>([])
  const [courses, setCourses] = useState<GapCourseOption[]>([])
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const [draft, setDraft] = useState<DraftRule[]>([])
  const [rankId, setRankId] = useState('')
  const [courseId, setCourseId] = useState('')
  const [months, setMonths] = useState(String(DEFAULT_MONTHS))
  const [title, setTitle] = useState('')
  const [rationale, setRationale] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setLoadError(null)
    Promise.all([
      gapsApi.rules(controller.signal),
      gapsApi.courses('catalogue', controller.signal),
      personnelApi.reference(controller.signal),
    ])
      .then(([ruleResponse, courseResponse, reference]) => {
        setRules(ruleResponse.items)
        setDraft(ruleResponse.items.map(toDraft))
        setCourses(courseResponse.items)
        setRanks(reference.ranks)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setLoadError(
          errorMessage(
            requestError,
            'The progression rulebook could not be loaded.',
          ),
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })
    return () => controller.abort()
  }, [])

  const rankTitles = useMemo(
    () => new Map(ranks.map((rank) => [rank.id, rank.title])),
    [ranks],
  )
  const courseLabels = useMemo(
    () => new Map(courses.map((course) => [course.id, `${course.code} — ${course.title}`])),
    [courses],
  )

  const duplicate = draft.some(
    (rule) => rule.rank_id === rankId && rule.course_id === courseId,
  )

  function handleAdd() {
    setFormError(null)
    if (!rankId || !courseId) {
      setFormError('Select both the rank cohort and the mandatory course.')
      return
    }
    const parsedMonths = Number(months)
    if (!Number.isInteger(parsedMonths) || parsedMonths < 1 || parsedMonths > 120) {
      setFormError('The time-in-rank limit must be a whole number between 1 and 120 months.')
      return
    }
    if (duplicate) {
      setFormError('This rank already has a rule for that course.')
      return
    }
    setDraft((current) => [
      ...current,
      {
        rank_id: rankId,
        course_id: courseId,
        max_time_in_rank_months: parsedMonths,
        title: title.trim(),
        rationale: rationale.trim(),
        is_active: true,
      },
    ])
    setTitle('')
    setRationale('')
  }

  function handleRemove(index: number) {
    setDraft((current) => current.filter((_, position) => position !== index))
  }

  function toggleActive(index: number) {
    setDraft((current) =>
      current.map((rule, position) =>
        position === index ? { ...rule, is_active: !rule.is_active } : rule,
      ),
    )
  }

  async function handleSave() {
    if (saving) {
      return
    }
    setSaving(true)
    setFormError(null)
    const payload: CareerRuleInput[] = draft.map((rule) => ({ ...rule }))
    try {
      const response = await gapsApi.replaceRules(payload)
      setRules(response.items)
      setDraft(response.items.map(toDraft))
      onSaved()
    } catch (requestError) {
      setFormError(
        errorMessage(requestError, 'The rulebook could not be saved.'),
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      title="Career progression rulebook"
      eyebrow="Career gap analysis"
      description="A rule marks every officer in a rank cohort who has not completed the mandatory course within the tenure limit."
      width="xl"
      onClose={onClose}
      footer={
        canManage ? (
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-[11px] leading-4 text-ink-500">
              Saving replaces the rulebook atomically and writes an audit entry.
            </p>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={onClose} className="ocms-btn-secondary" disabled={saving}>
                Close
              </button>
              <button
                type="button"
                onClick={handleSave}
                disabled={saving || loading || loadError !== null}
                className="ocms-btn-primary"
              >
                {saving ? (
                  <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Save className="h-4 w-4" aria-hidden="true" />
                )}
                Save rulebook
              </button>
            </div>
          </div>
        ) : (
          <div className="flex justify-end">
            <button type="button" onClick={onClose} className="ocms-btn-secondary">
              Close
            </button>
          </div>
        )
      }
    >
      {loading ? (
        <p
          role="status"
          className="flex items-center justify-center gap-2 py-10 text-xs text-ink-500"
        >
          <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading the rulebook…
        </p>
      ) : loadError ? (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
          {loadError}
        </div>
      ) : (
        <div className="space-y-5">
          {draft.length === 0 ? (
            <div className="rounded-lg border border-cream-200">
              <EmptyState
                compact
                icon={BookMarked}
                title="No progression rules defined"
                description={
                  canManage
                    ? 'Add a rank cohort and its mandatory course to start flagging overdue officers.'
                    : 'An administrator has not configured the mandatory career-progression rulebook yet.'
                }
              />
            </div>
          ) : (
            <ul className="divide-y divide-cream-200 rounded-lg border border-cream-200">
              {draft.map((rule, index) => (
                <li
                  key={`${rule.rank_id}-${rule.course_id}`}
                  className="flex flex-wrap items-start gap-3 px-3 py-2.5"
                >
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-semibold text-forest-900">
                      {rankTitles.get(rule.rank_id) ?? 'Unknown rank'} ·{' '}
                      {courseLabels.get(rule.course_id) ?? 'Unknown course'}
                    </p>
                    <p className="text-[11px] text-ink-500">
                      Overdue after {rule.max_time_in_rank_months} month
                      {rule.max_time_in_rank_months === 1 ? '' : 's'} in rank
                      {rule.title ? ` · ${rule.title}` : ''}
                    </p>
                    {rule.rationale ? (
                      <p className="mt-0.5 text-[11px] leading-4 text-ink-500">
                        {rule.rationale}
                      </p>
                    ) : null}
                  </div>
                  {canManage ? (
                    <div className="flex items-center gap-2">
                      <label className="flex items-center gap-1.5 text-[11px] text-ink-600">
                        <input
                          type="checkbox"
                          checked={rule.is_active}
                          onChange={() => toggleActive(index)}
                          className="h-3.5 w-3.5 accent-forest-800"
                        />
                        Active
                      </label>
                      <button
                        type="button"
                        onClick={() => handleRemove(index)}
                        className="flex h-7 w-7 items-center justify-center rounded-md border border-cream-200 text-ink-500 transition-colors hover:border-red-300 hover:text-red-700"
                        aria-label={`Remove rule for ${rankTitles.get(rule.rank_id) ?? 'rank'}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>
                  ) : (
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${
                        rule.is_active
                          ? 'bg-emerald-50 text-emerald-700 ring-emerald-200'
                          : 'bg-cream-100 text-ink-600 ring-cream-300'
                      }`}
                    >
                      {rule.is_active ? 'Active' : 'Paused'}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}

          {canManage ? (
            <section
              aria-labelledby="add-rule-heading"
              className="rounded-lg border border-cream-200 bg-cream-50/50 p-3"
            >
              <h3 id="add-rule-heading" className="text-xs font-semibold text-forest-900">
                Add a rule
              </h3>
              <div className="mt-2 grid gap-2 sm:grid-cols-3">
                <div>
                  <label htmlFor="rule-rank" className="ocms-label">
                    Rank cohort
                  </label>
                  <select
                    id="rule-rank"
                    value={rankId}
                    onChange={(event) => setRankId(event.target.value)}
                    className="ocms-input"
                  >
                    <option value="">Select rank</option>
                    {ranks.map((rank) => (
                      <option key={rank.id} value={rank.id}>
                        {rank.title}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="rule-course" className="ocms-label">
                    Mandatory course
                  </label>
                  <select
                    id="rule-course"
                    value={courseId}
                    onChange={(event) => setCourseId(event.target.value)}
                    className="ocms-input"
                  >
                    <option value="">Select course</option>
                    {courses.map((course) => (
                      <option key={course.id} value={course.id}>
                        {course.code} — {course.title}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="rule-months" className="ocms-label">
                    Tenure limit (months)
                  </label>
                  <input
                    id="rule-months"
                    type="number"
                    min={1}
                    max={120}
                    value={months}
                    onChange={(event) => setMonths(event.target.value)}
                    className="ocms-input"
                  />
                </div>
              </div>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                <div>
                  <label htmlFor="rule-title" className="ocms-label">
                    Rule title (optional)
                  </label>
                  <input
                    id="rule-title"
                    value={title}
                    maxLength={160}
                    onChange={(event) => setTitle(event.target.value)}
                    placeholder="e.g. Junior Staff Course gate"
                    className="ocms-input"
                  />
                </div>
                <div>
                  <label htmlFor="rule-rationale" className="ocms-label">
                    Rationale (optional)
                  </label>
                  <input
                    id="rule-rationale"
                    value={rationale}
                    maxLength={2000}
                    onChange={(event) => setRationale(event.target.value)}
                    placeholder="Policy basis for the limit"
                    className="ocms-input"
                  />
                </div>
              </div>
              <div className="mt-2 flex justify-end">
                <button type="button" onClick={handleAdd} className="ocms-btn-secondary px-3 py-1.5 text-xs">
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add rule
                </button>
              </div>
            </section>
          ) : null}

          {formError ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-[11px] leading-4 text-red-800"
            >
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {formError}
            </div>
          ) : null}

          {rules && rules.length !== draft.length && canManage ? (
            <p className="text-[11px] text-amber-700">
              Unsaved changes: {draft.length} rule{draft.length === 1 ? '' : 's'} will replace the
              current {rules.length}.
            </p>
          ) : null}
        </div>
      )}
    </Modal>
  )
}
