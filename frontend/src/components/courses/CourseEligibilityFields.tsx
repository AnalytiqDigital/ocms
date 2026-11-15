import { useId } from 'react'
import {
  AlertCircle,
  BadgeCheck,
  Check,
  Plus,
  Trash2,
} from 'lucide-react'

import { COURSE_STATUS_LABELS } from '@/lib/courses'
import {
  configuredPrerequisiteCount,
  emptyPrerequisiteDraft,
  type EligibilityDraft,
  type PrerequisiteDraft,
} from '@/lib/courseEligibility'
import type { CourseReference } from '@/types/courses'

interface CourseEligibilityFieldsProps {
  reference: CourseReference
  value: EligibilityDraft
  onChange: (next: EligibilityDraft) => void
  currentCourseId?: string
  disabled?: boolean
}

interface SelectionOption {
  id: string
  label: string
  hint?: string
}

interface SelectionGroupProps {
  id: string
  legend: string
  hint: string
  options: SelectionOption[]
  selected: string[]
  disabled?: boolean
  onChange: (next: string[]) => void
}

function SelectionGroup({
  id,
  legend,
  hint,
  options,
  selected,
  disabled = false,
  onChange,
}: SelectionGroupProps) {
  const selectedSet = new Set(selected)

  function toggle(optionId: string) {
    onChange(
      selectedSet.has(optionId)
        ? selected.filter((value) => value !== optionId)
        : [...selected, optionId],
    )
  }

  return (
    <fieldset className="min-w-0" aria-describedby={`${id}-hint`}>
      <div className="mb-1.5 flex flex-wrap items-end justify-between gap-2">
        <legend className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
          {legend}
          <span className="ml-1 text-gold-600">({selected.length} selected)</span>
        </legend>
        <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.08em]">
          <button
            type="button"
            disabled={disabled || selected.length === options.length}
            onClick={() => onChange(options.map((option) => option.id))}
            className="text-forest-700 transition-colors hover:text-gold-600 disabled:cursor-not-allowed disabled:opacity-40"
          >
            All
          </button>
          <span className="text-cream-300" aria-hidden="true">
            /
          </span>
          <button
            type="button"
            disabled={disabled || selected.length === 0}
            onClick={() => onChange([])}
            className="text-forest-700 transition-colors hover:text-gold-600 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Clear
          </button>
        </div>
      </div>
      <p id={`${id}-hint`} className="mb-2 text-[11px] leading-4 text-ink-500">
        {hint}
      </p>
      <div className="grid max-h-56 gap-2 overflow-y-auto rounded-xl border border-cream-200 bg-white p-2 sm:grid-cols-2">
        {options.map((option) => (
          <label
            key={option.id}
            className={`flex cursor-pointer items-start gap-2 rounded-lg border px-2.5 py-2 transition-colors ${
              selectedSet.has(option.id)
                ? 'border-forest-300 bg-forest-50/70'
                : 'border-transparent hover:border-cream-200 hover:bg-cream-50/70'
            }`}
          >
            <input
              type="checkbox"
              checked={selectedSet.has(option.id)}
              disabled={disabled}
              onChange={() => toggle(option.id)}
              className="mt-0.5 h-4 w-4 shrink-0 rounded border-cream-300 accent-forest-700"
            />
            <span className="min-w-0">
              <span className="block truncate text-xs font-semibold text-forest-900">
                {option.label}
              </span>
              {option.hint ? (
                <span className="block truncate text-[11px] text-ink-500">
                  {option.hint}
                </span>
              ) : null}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

function Criterion({
  label,
  detail,
  met,
}: {
  label: string
  detail: string
  met: boolean
}) {
  return (
    <div
      className={`flex items-start gap-2 rounded-lg border px-2.5 py-2 ${
        met
          ? 'border-emerald-200 bg-emerald-50/70'
          : 'border-amber-200 bg-amber-50/70'
      }`}
    >
      {met ? (
        <BadgeCheck
          className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700"
          aria-hidden="true"
        />
      ) : (
        <AlertCircle
          className="mt-0.5 h-4 w-4 shrink-0 text-amber-700"
          aria-hidden="true"
        />
      )}
      <span className="min-w-0">
        <span className="block text-[11px] font-semibold text-forest-900">
          {label}
        </span>
        <span className="block text-[10px] uppercase tracking-[0.08em] text-ink-500">
          {detail}
        </span>
      </span>
    </div>
  )
}

export function CourseEligibilityFields({
  reference,
  value,
  onChange,
  currentCourseId,
  disabled = false,
}: CourseEligibilityFieldsProps) {
  const idPrefix = useId()
  const selectedPrerequisiteIds = new Set(
    value.prerequisites
      .map((entry) => entry.prerequisite_course_id)
      .filter(Boolean),
  )

  function update(patch: Partial<EligibilityDraft>) {
    onChange({ ...value, ...patch })
  }

  function updatePrerequisite(index: number, patch: Partial<PrerequisiteDraft>) {
    update({
      prerequisites: value.prerequisites.map((entry, entryIndex) =>
        entryIndex === index ? { ...entry, ...patch } : entry,
      ),
    })
  }

  function removePrerequisite(index: number) {
    update({
      prerequisites: value.prerequisites.filter(
        (_, entryIndex) => entryIndex !== index,
      ),
    })
  }

  const rankOptions = reference.ranks.map((rank) => ({
    id: rank.id,
    label: rank.abbreviation,
    hint: rank.title,
  }))
  const corpsOptions = reference.corps.map((corps) => ({
    id: corps.id,
    label: corps.code,
    hint: corps.name.replace('Nigerian Army ', ''),
  }))
  const officerTypeOptions = reference.officer_types.map((officerType) => ({
    id: officerType.id,
    label: officerType.code,
    hint: officerType.name,
  }))

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-gold-200 bg-gold-200/20 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs font-semibold text-forest-900">
            Mandatory qualifying criteria
          </p>
          <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-gold-700">
            Ranks · Corps · Prerequisites
          </p>
        </div>
        <div className="mt-2 grid gap-2 sm:grid-cols-3">
          <Criterion
            met={value.eligible_rank_ids.length > 0}
            label="Eligible ranks"
            detail={
              value.eligible_rank_ids.length > 0
                ? `${value.eligible_rank_ids.length} selected`
                : 'Required'
            }
          />
          <Criterion
            met={value.eligible_corps_ids.length > 0}
            label="Eligible corps"
            detail={
              value.eligible_corps_ids.length > 0
                ? `${value.eligible_corps_ids.length} selected`
                : 'Required'
            }
          />
          <Criterion
            met={
              value.prerequisites.length === 0 ||
              configuredPrerequisiteCount(value) > 0
            }
            label="Prerequisites"
            detail={
              configuredPrerequisiteCount(value) > 0
                ? `${configuredPrerequisiteCount(value)} configured`
                : 'Optional'
            }
          />
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <SelectionGroup
          id={`${idPrefix}-ranks`}
          legend="Eligible ranks"
          hint="Only officers holding one of these ranks may be nominated."
          options={rankOptions}
          selected={value.eligible_rank_ids}
          disabled={disabled}
          onChange={(next) => update({ eligible_rank_ids: next })}
        />
        <SelectionGroup
          id={`${idPrefix}-corps`}
          legend="Eligible corps"
          hint="Only officers serving in one of these corps may be nominated."
          options={corpsOptions}
          selected={value.eligible_corps_ids}
          disabled={disabled}
          onChange={(next) => update({ eligible_corps_ids: next })}
        />
      </div>

      <SelectionGroup
        id={`${idPrefix}-officer-types`}
        legend="Eligible officer types (optional)"
        hint="Leave blank to allow every officer type, or restrict the course to regular, recruit, short service, and other cadres."
        options={officerTypeOptions}
        selected={value.eligible_officer_type_ids}
        disabled={disabled}
        onChange={(next) => update({ eligible_officer_type_ids: next })}
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label
            htmlFor={`${idPrefix}-min-rank`}
            className="ocms-label"
          >
            Minimum time in rank (months)
          </label>
          <input
            id={`${idPrefix}-min-rank`}
            type="number"
            min={0}
            max={240}
            step={1}
            value={value.min_time_in_rank_months}
            disabled={disabled}
            onChange={(event) =>
              update({ min_time_in_rank_months: event.target.value })
            }
            className="ocms-input"
          />
        </div>
        <div>
          <label
            htmlFor={`${idPrefix}-min-service`}
            className="ocms-label"
          >
            Minimum years of service
          </label>
          <input
            id={`${idPrefix}-min-service`}
            type="number"
            min={0}
            max={60}
            step={1}
            value={value.min_years_of_service}
            disabled={disabled}
            onChange={(event) =>
              update({ min_years_of_service: event.target.value })
            }
            className="ocms-input"
          />
        </div>
        <div className="sm:col-span-2">
          <label
            htmlFor={`${idPrefix}-additional`}
            className="ocms-label"
          >
            Additional requirements
          </label>
          <textarea
            id={`${idPrefix}-additional`}
            rows={3}
            maxLength={2000}
            value={value.additional_requirements}
            disabled={disabled}
            onChange={(event) =>
              update({ additional_requirements: event.target.value })
            }
            className="ocms-input resize-y"
            placeholder="Medical fitness, security clearance, command recommendation, or other conditions."
          />
        </div>
      </div>

      <div>
        <div className="mb-2 flex flex-wrap items-end justify-between gap-2">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
              Prerequisite courses and entry requirements
            </p>
            <p className="mt-0.5 text-[11px] leading-4 text-ink-500">
              Add a prior course, a written entry requirement, or both. Both are
              optional; written requirements are advisory and verified at
              nomination review.
            </p>
          </div>
          <button
            type="button"
            disabled={disabled}
            onClick={() =>
              update({
                prerequisites: [
                  ...value.prerequisites,
                  emptyPrerequisiteDraft(),
                ],
              })
            }
            className="ocms-btn-secondary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add prerequisite
          </button>
        </div>

        <div className="space-y-3">
          {value.prerequisites.length === 0 ? (
            <p className="rounded-lg border border-dashed border-cream-300 bg-cream-50/60 px-4 py-3 text-xs text-ink-500">
              No prerequisite configured. Courses without a prerequisite are
              permitted; a prior course is enforced automatically when added.
            </p>
          ) : null}

          {value.prerequisites.map((entry, index) => {
            const availableCourses = reference.prerequisite_courses.filter(
              (course) =>
                course.id !== currentCourseId &&
                (course.id === entry.prerequisite_course_id ||
                  !selectedPrerequisiteIds.has(course.id)),
            )

            return (
              <div
                key={entry.key}
                className="rounded-xl border border-cream-200 bg-cream-50/50 p-3"
              >
                <div className="mb-2 flex items-center justify-between gap-2">
                  <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                    Prerequisite {index + 1}
                  </p>
                  <button
                    type="button"
                    disabled={disabled}
                    onClick={() => removePrerequisite(index)}
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-ink-500 transition-colors hover:text-red-700 disabled:opacity-40"
                  >
                    <Trash2 className="h-3 w-3" aria-hidden="true" />
                    Remove
                  </button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor={`${idPrefix}-prereq-course-${entry.key}`}
                      className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                    >
                      Prior course
                    </label>
                    <select
                      id={`${idPrefix}-prereq-course-${entry.key}`}
                      value={entry.prerequisite_course_id}
                      disabled={disabled}
                      onChange={(event) =>
                        updatePrerequisite(index, {
                          prerequisite_course_id: event.target.value,
                        })
                      }
                      className="ocms-input bg-white"
                    >
                      <option value="">No prior course</option>
                      {availableCourses.map((course) => (
                        <option key={course.id} value={course.id}>
                          {course.code} · {course.title} (
                          {COURSE_STATUS_LABELS[course.status]})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label
                      htmlFor={`${idPrefix}-prereq-requirement-${entry.key}`}
                      className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                    >
                      Entry requirement
                    </label>
                    <input
                      id={`${idPrefix}-prereq-requirement-${entry.key}`}
                      value={entry.requirement}
                      disabled={disabled}
                      onChange={(event) =>
                        updatePrerequisite(index, {
                          requirement: event.target.value,
                        })
                      }
                      className="ocms-input"
                      placeholder="e.g. Five years commissioned service"
                      maxLength={250}
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label
                      htmlFor={`${idPrefix}-prereq-notes-${entry.key}`}
                      className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                    >
                      Notes
                    </label>
                    <input
                      id={`${idPrefix}-prereq-notes-${entry.key}`}
                      value={entry.notes}
                      disabled={disabled}
                      onChange={(event) =>
                        updatePrerequisite(index, {
                          notes: event.target.value,
                        })
                      }
                      className="ocms-input"
                      placeholder="Screening guidance for nominating units"
                      maxLength={500}
                    />
                  </div>
                  <label className="flex items-center gap-2 text-xs text-ink-700 sm:col-span-2">
                    <input
                      type="checkbox"
                      checked={entry.is_mandatory}
                      disabled={disabled}
                      onChange={(event) =>
                        updatePrerequisite(index, {
                          is_mandatory: event.target.checked,
                        })
                      }
                      className="h-4 w-4 rounded border-cream-300 accent-forest-700"
                    />
                    Mandatory prerequisite
                  </label>
                </div>
              </div>
            )
          })}
        </div>
      </div>

      <div className="flex items-start gap-2 rounded-lg border border-cream-200 bg-cream-50/60 px-3 py-2 text-[11px] leading-4 text-ink-600">
        <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-forest-700" aria-hidden="true" />
        <p>
          Rank and corps are enforced by the API. Prerequisites are optional;
          written entry requirements are advisory and verified at nomination
          review.
        </p>
      </div>
    </div>
  )
}
