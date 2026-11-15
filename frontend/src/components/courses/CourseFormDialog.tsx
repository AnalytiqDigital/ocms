import {
  useEffect,
  useId,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react'
import {
  FolderPlus,
  GraduationCap,
  LoaderCircle,
  Plus,
  Save,
  Trash2,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { CourseEligibilityFields } from '@/components/courses/CourseEligibilityFields'
import { ApiError } from '@/lib/api'
import { courseApi } from '@/lib/courses'
import {
  eligibilityDraftError,
  eligibilityDraftFromCourse,
  eligibilityInputFromDraft,
  emptyEligibilityDraft,
  type EligibilityDraft,
} from '@/lib/courseEligibility'
import type {
  CourseCategory,
  CourseCreateInput,
  CourseDetail,
  CourseFinancialInput,
  CourseMaterialInput,
  CourseReference,
  CourseUpdateInput,
  MaterialType,
} from '@/types/courses'

interface CourseFormDialogProps {
  mode: 'create' | 'edit'
  course?: CourseDetail
  reference: CourseReference | null
  onClose: () => void
  onSaved: (course: CourseDetail) => void
  onReferenceChanged?: () => void
}

interface CourseFormState {
  code: string
  legacy_number: string
  title: string
  category_id: string
  organising_body: string
  description: string
  nomination_open_date: string
  nomination_close_date: string
  start_date: string
  end_date: string
  slots: string
  fee_amount: string
  allowance_amount: string
  currency: string
  funding_source: string
  budget_code: string
  remarks: string
}

interface MaterialDraft {
  key: string
  title: string
  material_type: MaterialType
  reference: string
  is_required: boolean
}

const COURSE_CODE_PATTERN = /^[A-Z0-9][A-Z0-9/-]{2,39}$/

let materialKeySeed = 0

function nextMaterialKey(): string {
  materialKeySeed += 1
  return `material-${materialKeySeed}`
}

function emptyMaterial(): MaterialDraft {
  return {
    key: nextMaterialKey(),
    title: '',
    material_type: 'syllabus',
    reference: '',
    is_required: false,
  }
}

function buildInitialState(course?: CourseDetail): CourseFormState {
  return {
    code: course?.code ?? '',
    legacy_number:
      course?.legacy_number !== null && course?.legacy_number !== undefined
        ? String(course.legacy_number)
        : '',
    title: course?.title ?? '',
    category_id: course?.category.id ?? '',
    organising_body: course?.organising_body ?? '',
    description: course?.description ?? '',
    nomination_open_date: course?.nomination_open_date ?? '',
    nomination_close_date: course?.nomination_close_date ?? '',
    start_date: course?.start_date ?? '',
    end_date: course?.end_date ?? '',
    slots: course?.slots !== null && course?.slots !== undefined ? String(course.slots) : '',
    fee_amount: course?.financial?.fee_amount ?? '0',
    allowance_amount: course?.financial?.allowance_amount ?? '0',
    currency: course?.financial?.currency ?? 'NGN',
    funding_source: course?.financial?.funding_source ?? '',
    budget_code: course?.financial?.budget_code ?? '',
    remarks: course?.financial?.remarks ?? '',
  }
}

function buildMaterialDrafts(course?: CourseDetail): MaterialDraft[] {
  if (!course || course.materials.length === 0) {
    return []
  }
  return course.materials.map((material) => ({
    key: nextMaterialKey(),
    title: material.title,
    material_type: material.material_type,
    reference: material.reference ?? '',
    is_required: material.is_required,
  }))
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function validateDateOrder(form: CourseFormState): string | null {
  if (
    form.nomination_open_date &&
    form.nomination_close_date &&
    form.nomination_close_date < form.nomination_open_date
  ) {
    return 'Nomination close date cannot precede the nomination opening date.'
  }
  if (
    form.start_date &&
    form.end_date &&
    form.end_date < form.start_date
  ) {
    return 'Course end date cannot precede the course start date.'
  }
  if (
    form.nomination_close_date &&
    form.start_date &&
    form.nomination_close_date > form.start_date
  ) {
    return 'Nominations must close on or before the course start date.'
  }
  return null
}

function validateForm(
  form: CourseFormState,
  eligibility: EligibilityDraft,
  materials: MaterialDraft[],
): string | null {
  const code = form.code.trim().toUpperCase()
  if (!COURSE_CODE_PATTERN.test(code)) {
    return 'Course code must be 3–40 characters using letters, digits, slashes, or hyphens.'
  }
  if (form.legacy_number.trim()) {
    const legacy = Number(form.legacy_number)
    if (!Number.isInteger(legacy) || legacy < 1 || legacy > 9999) {
      return 'Legacy sequence number must be a whole number between 1 and 9999.'
    }
  }
  if (form.title.trim().length < 3) {
    return 'Course title must be at least 3 characters.'
  }
  if (!form.category_id) {
    return 'Select a course category.'
  }
  if (form.organising_body.trim().length < 2) {
    return 'Organising body is required.'
  }

  const slots = Number(form.slots)
  if (!Number.isInteger(slots) || slots < 1 || slots > 10000) {
    return 'Slots must be a whole number between 1 and 10,000.'
  }

  const dateError = validateDateOrder(form)
  if (dateError) {
    return dateError
  }

  const fee = Number(form.fee_amount || 0)
  const allowance = Number(form.allowance_amount || 0)
  if (!Number.isFinite(fee) || fee < 0) {
    return 'Course fee must be zero or a positive amount.'
  }
  if (!Number.isFinite(allowance) || allowance < 0) {
    return 'Allowance must be zero or a positive amount.'
  }
  if (!/^[A-Za-z]{3}$/.test(form.currency.trim())) {
    return 'Currency must be a three-letter code such as NGN.'
  }
  if (form.funding_source.trim().length < 2) {
    return 'Funding source is required.'
  }

  const eligibilityError = eligibilityDraftError(eligibility)
  if (eligibilityError) {
    return eligibilityError
  }

  if (materials.some((material) => material.title.trim().length < 2)) {
    return 'Every course material needs a title of at least 2 characters.'
  }

  return null
}

function buildFinancialPayload(form: CourseFormState): CourseFinancialInput {
  return {
    fee_amount: form.fee_amount.trim() || '0',
    allowance_amount: form.allowance_amount.trim() || '0',
    currency: form.currency.trim().toUpperCase(),
    funding_source: form.funding_source.trim(),
    budget_code: form.budget_code.trim() || null,
    remarks: form.remarks.trim(),
  }
}

function buildMaterialPayload(materials: MaterialDraft[]): CourseMaterialInput[] {
  return materials.map((material, index) => ({
    title: material.title.trim(),
    material_type: material.material_type,
    reference: material.reference.trim() || null,
    is_required: material.is_required,
    display_order: index,
  }))
}

function basePayload(
  form: CourseFormState,
  eligibility: EligibilityDraft,
  materials: MaterialDraft[],
) {
  return {
    code: form.code.trim().toUpperCase(),
    legacy_number: form.legacy_number.trim()
      ? Number(form.legacy_number)
      : null,
    title: form.title.trim(),
    category_id: form.category_id,
    organising_body: form.organising_body.trim(),
    description: form.description.trim(),
    nomination_open_date: form.nomination_open_date || null,
    nomination_close_date: form.nomination_close_date || null,
    start_date: form.start_date || null,
    end_date: form.end_date || null,
    slots: Number(form.slots),
    eligibility: eligibilityInputFromDraft(eligibility),
    financial: buildFinancialPayload(form),
    materials: buildMaterialPayload(materials),
  }
}

function buildCreatePayload(
  form: CourseFormState,
  eligibility: EligibilityDraft,
  materials: MaterialDraft[],
): CourseCreateInput {
  return basePayload(form, eligibility, materials)
}

function buildUpdatePayload(
  form: CourseFormState,
  eligibility: EligibilityDraft,
  materials: MaterialDraft[],
): CourseUpdateInput {
  return basePayload(form, eligibility, materials)
}

interface FieldProps {
  id: string
  label: string
  required?: boolean
  hint?: string
  className?: string
  children: ReactNode
}

function Field({
  id,
  label,
  required = false,
  hint,
  className = '',
  children,
}: FieldProps) {
  return (
    <div className={className}>
      <label htmlFor={id} className="ocms-label">
        {label}
        {required ? (
          <span className="ml-0.5 text-red-600" aria-hidden="true">
            *
          </span>
        ) : null}
      </label>
      {children}
      {hint ? (
        <p className="mt-1 text-[11px] leading-4 text-ink-500">{hint}</p>
      ) : null}
    </div>
  )
}

function FormSection({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <section className="border-t border-cream-200 pt-5 first:border-t-0 first:pt-0">
      <div className="mb-3">
        <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-gold-600">
          {title}
        </h3>
        {description ? (
          <p className="mt-1 text-[11px] leading-4 text-ink-500">
            {description}
          </p>
        ) : null}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">{children}</div>
    </section>
  )
}

export function CourseFormDialog({
  mode,
  course,
  reference: providedReference,
  onClose,
  onSaved,
  onReferenceChanged,
}: CourseFormDialogProps) {
  const formId = useId()
  const [form, setForm] = useState<CourseFormState>(() =>
    buildInitialState(course),
  )
  const [eligibility, setEligibility] = useState<EligibilityDraft>(() =>
    course ? eligibilityDraftFromCourse(course) : emptyEligibilityDraft(),
  )
  const [materials, setMaterials] = useState<MaterialDraft[]>(() =>
    buildMaterialDrafts(course),
  )
  const [reference, setReference] = useState<CourseReference | null>(
    providedReference ?? null,
  )
  const [categories, setCategories] = useState<CourseCategory[]>(
    providedReference?.categories ?? [],
  )
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [referenceAttempt, setReferenceAttempt] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const [showCategoryForm, setShowCategoryForm] = useState(false)
  const [newCategory, setNewCategory] = useState({
    code: '',
    name: '',
    description: '',
  })
  const [categoryError, setCategoryError] = useState<string | null>(null)
  const [categorySaving, setCategorySaving] = useState(false)

  useEffect(() => {
    if (reference) {
      return
    }
    const controller = new AbortController()
    setReferenceError(null)
    courseApi
      .reference(controller.signal)
      .then((data) => {
        setReference(data)
        setCategories(data.categories)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          requestError instanceof Error
            ? requestError.message
            : 'Course reference data could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [reference, referenceAttempt])

  function update(patch: Partial<CourseFormState>) {
    setForm((current) => ({ ...current, ...patch }))
  }

  function updateMaterial(index: number, patch: Partial<MaterialDraft>) {
    setMaterials((current) =>
      current.map((entry, entryIndex) =>
        entryIndex === index ? { ...entry, ...patch } : entry,
      ),
    )
  }

  async function handleCreateCategory() {
    setCategoryError(null)
    const code = newCategory.code.trim().toUpperCase()
    const name = newCategory.name.trim()
    if (!/^[A-Z0-9][A-Z0-9-]{1,29}$/.test(code)) {
      setCategoryError(
        'Category code must be 2–30 characters using letters, digits, or hyphens.',
      )
      return
    }
    if (name.length < 2) {
      setCategoryError('Category name must be at least 2 characters.')
      return
    }

    setCategorySaving(true)
    try {
      const created = await courseApi.createCategory({
        code,
        name,
        description: newCategory.description.trim(),
      })
      setCategories((current) => [...current, created])
      update({ category_id: created.id })
      setShowCategoryForm(false)
      setNewCategory({ code: '', name: '', description: '' })
      onReferenceChanged?.()
    } catch (requestError) {
      setCategoryError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The course category could not be created.',
      )
    } finally {
      setCategorySaving(false)
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)

    const validationError = validateForm(form, eligibility, materials)
    if (validationError) {
      setError(validationError)
      return
    }

    setSubmitting(true)
    try {
      if (mode === 'create') {
        const saved = await courseApi.create(
          buildCreatePayload(form, eligibility, materials),
        )
        onSaved(saved)
        return
      }

      if (!course) {
        setError('The course record could not be loaded for editing.')
        return
      }
      const saved = await courseApi.update(
        course.id,
        buildUpdatePayload(form, eligibility, materials),
      )
      onSaved(saved)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The course could not be saved. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal
      title={mode === 'create' ? 'Create course' : 'Edit course'}
      eyebrow="Course catalogue"
      description={
        mode === 'create'
          ? 'Courses are created as drafts with a mandatory eligibility configuration. Publish once dates, slots, and financials are complete.'
          : 'Update course details, eligibility criteria, financials, and learning materials. Published courses keep their lifecycle history.'
      }
      width="xl"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-ink-500">
            Fields marked <span className="text-red-600">*</span> are required.
            Rank and corps are mandatory eligibility criteria.
          </p>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="ocms-btn-secondary"
            >
              Cancel
            </button>
            <button
              type="submit"
              form={formId}
              disabled={!reference || submitting}
              className="ocms-btn-primary"
            >
              {submitting ? (
                <LoaderCircle
                  className="h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
              ) : mode === 'create' ? (
                <GraduationCap className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Save className="h-4 w-4" aria-hidden="true" />
              )}
              {mode === 'create' ? 'Create course' : 'Save changes'}
            </button>
          </div>
        </div>
      }
    >
      {reference === null ? (
        referenceError ? (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
          >
            <p>{referenceError}</p>
            <button
              type="button"
              onClick={() => {
                setReference(null)
                setReferenceAttempt((attempt) => attempt + 1)
              }}
              className="mt-2 font-semibold underline underline-offset-2"
            >
              Retry reference load
            </button>
          </div>
        ) : (
          <p className="py-10 text-center text-sm text-ink-500">
            Loading course categories, ranks, corps, and prerequisites…
          </p>
        )
      ) : (
        <form id={formId} onSubmit={handleSubmit} className="space-y-6">
          {error ? (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
            >
              {error}
            </div>
          ) : null}

          <FormSection
            title="Course identity"
            description="Catalogue reference, ownership, and purpose of the course."
          >
            <Field id="course-code" label="Course code" required>
              <input
                id="course-code"
                value={form.code}
                onChange={(event) =>
                  update({ code: event.target.value.toUpperCase() })
                }
                className="ocms-input font-mono uppercase"
                placeholder="e.g. PL-CC-03"
                autoComplete="off"
                required
              />
            </Field>
            <Field
              id="course-legacy-number"
              label="Legacy sequence number"
              hint="Optional historical number used to align the catalogue with earlier course registers."
            >
              <input
                id="course-legacy-number"
                type="number"
                min={1}
                max={9999}
                step={1}
                value={form.legacy_number}
                onChange={(event) =>
                  update({ legacy_number: event.target.value })
                }
                className="ocms-input"
                placeholder="e.g. 15"
              />
            </Field>
            <Field
              id="course-title"
              label="Course title"
              required
              className="sm:col-span-2"
            >
              <input
                id="course-title"
                value={form.title}
                onChange={(event) => update({ title: event.target.value })}
                className="ocms-input"
                placeholder="e.g. Company Commanders' Course"
                required
              />
            </Field>
            <Field id="course-category" label="Category" required>
              <div className="flex gap-2">
                <select
                  id="course-category"
                  value={form.category_id}
                  onChange={(event) =>
                    update({ category_id: event.target.value })
                  }
                  className="ocms-input bg-white"
                  required
                >
                  <option value="">Select category</option>
                  {categories.map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.code} · {category.name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setShowCategoryForm((current) => !current)}
                  className="ocms-btn-secondary shrink-0 px-3"
                  aria-expanded={showCategoryForm}
                >
                  <FolderPlus className="h-4 w-4" aria-hidden="true" />
                  New
                </button>
              </div>
            </Field>
            <Field id="course-organising-body" label="Organising body" required>
              <input
                id="course-organising-body"
                value={form.organising_body}
                onChange={(event) =>
                  update({ organising_body: event.target.value })
                }
                className="ocms-input"
                placeholder="e.g. Training and Doctrine Command"
                required
              />
            </Field>
            <Field
              id="course-description"
              label="Description"
              className="sm:col-span-2"
            >
              <textarea
                id="course-description"
                rows={3}
                maxLength={5000}
                value={form.description}
                onChange={(event) =>
                  update({ description: event.target.value })
                }
                className="ocms-input resize-y"
                placeholder="Aim, scope, and expected outcomes of the course."
              />
            </Field>

            {showCategoryForm ? (
              <div className="rounded-xl border border-gold-200 bg-gold-200/20 p-3 sm:col-span-2">
                <p className="text-xs font-semibold text-forest-900">
                  Add course category
                </p>
                <p className="mt-0.5 text-[11px] leading-4 text-ink-600">
                  Categories group the catalogue, for example BASIC, STAFF, or
                  CYBER.
                </p>
                {categoryError ? (
                  <p
                    role="alert"
                    className="mt-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[11px] text-red-800"
                  >
                    {categoryError}
                  </p>
                ) : null}
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  <Field id="new-category-code" label="Code" required>
                    <input
                      id="new-category-code"
                      value={newCategory.code}
                      onChange={(event) =>
                        setNewCategory((current) => ({
                          ...current,
                          code: event.target.value.toUpperCase(),
                        }))
                      }
                      className="ocms-input font-mono uppercase"
                      placeholder="e.g. STAFF"
                    />
                  </Field>
                  <Field id="new-category-name" label="Name" required>
                    <input
                      id="new-category-name"
                      value={newCategory.name}
                      onChange={(event) =>
                        setNewCategory((current) => ({
                          ...current,
                          name: event.target.value,
                        }))
                      }
                      className="ocms-input"
                      placeholder="e.g. Staff College Courses"
                    />
                  </Field>
                  <Field
                    id="new-category-description"
                    label="Description"
                    className="sm:col-span-2"
                  >
                    <input
                      id="new-category-description"
                      value={newCategory.description}
                      onChange={(event) =>
                        setNewCategory((current) => ({
                          ...current,
                          description: event.target.value,
                        }))
                      }
                      className="ocms-input"
                    />
                  </Field>
                  <div className="flex justify-end gap-2 sm:col-span-2">
                    <button
                      type="button"
                      onClick={() => {
                        setShowCategoryForm(false)
                        setCategoryError(null)
                      }}
                      className="ocms-btn-secondary px-3 py-1.5 text-xs"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={handleCreateCategory}
                      disabled={categorySaving}
                      className="ocms-btn-primary px-3 py-1.5 text-xs"
                    >
                      {categorySaving ? (
                        <LoaderCircle
                          className="h-3.5 w-3.5 animate-spin"
                          aria-hidden="true"
                        />
                      ) : (
                        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      Create category
                    </button>
                  </div>
                </div>
              </div>
            ) : null}
          </FormSection>

          <FormSection
            title="Schedule and capacity"
            description="Dates and slots are optional while drafting, but required before publication."
          >
            <Field id="course-nomination-open" label="Nominations open">
              <input
                id="course-nomination-open"
                type="date"
                value={form.nomination_open_date}
                onChange={(event) =>
                  update({ nomination_open_date: event.target.value })
                }
                className="ocms-input bg-white"
              />
            </Field>
            <Field id="course-nomination-close" label="Nominations close">
              <input
                id="course-nomination-close"
                type="date"
                value={form.nomination_close_date}
                onChange={(event) =>
                  update({ nomination_close_date: event.target.value })
                }
                className="ocms-input bg-white"
              />
            </Field>
            <Field id="course-start" label="Course start">
              <input
                id="course-start"
                type="date"
                value={form.start_date}
                onChange={(event) =>
                  update({ start_date: event.target.value })
                }
                className="ocms-input bg-white"
              />
            </Field>
            <Field id="course-end" label="Course end">
              <input
                id="course-end"
                type="date"
                value={form.end_date}
                onChange={(event) => update({ end_date: event.target.value })}
                className="ocms-input bg-white"
              />
            </Field>
            <Field id="course-slots" label="Slots" required>
              <input
                id="course-slots"
                type="number"
                min={1}
                max={10000}
                step={1}
                value={form.slots}
                onChange={(event) => update({ slots: event.target.value })}
                className="ocms-input"
                placeholder="e.g. 60"
                required
              />
            </Field>
          </FormSection>

          <FormSection
            title="Financial record"
            description="Course fee, allowances, and funding source held against the course."
          >
            <Field id="course-fee" label="Course fee">
              <input
                id="course-fee"
                type="number"
                min={0}
                step="0.01"
                value={form.fee_amount}
                onChange={(event) =>
                  update({ fee_amount: event.target.value })
                }
                className="ocms-input"
                placeholder="0.00"
              />
            </Field>
            <Field id="course-allowance" label="Allowance">
              <input
                id="course-allowance"
                type="number"
                min={0}
                step="0.01"
                value={form.allowance_amount}
                onChange={(event) =>
                  update({ allowance_amount: event.target.value })
                }
                className="ocms-input"
                placeholder="0.00"
              />
            </Field>
            <Field id="course-currency" label="Currency">
              <input
                id="course-currency"
                value={form.currency}
                onChange={(event) =>
                  update({ currency: event.target.value.toUpperCase() })
                }
                className="ocms-input font-mono uppercase"
                maxLength={3}
                placeholder="NGN"
              />
            </Field>
            <Field id="course-funding-source" label="Funding source" required>
              <input
                id="course-funding-source"
                value={form.funding_source}
                onChange={(event) =>
                  update({ funding_source: event.target.value })
                }
                className="ocms-input"
                placeholder="e.g. Army Training Vote"
                required
              />
            </Field>
            <Field id="course-budget-code" label="Budget code">
              <input
                id="course-budget-code"
                value={form.budget_code}
                onChange={(event) =>
                  update({ budget_code: event.target.value })
                }
                className="ocms-input font-mono"
                placeholder="e.g. TRG-2026-014"
              />
            </Field>
            <Field id="course-remarks" label="Remarks" className="sm:col-span-2">
              <textarea
                id="course-remarks"
                rows={2}
                maxLength={2000}
                value={form.remarks}
                onChange={(event) => update({ remarks: event.target.value })}
                className="ocms-input resize-y"
                placeholder="Funding notes, cost recovery arrangements, or approval references."
              />
            </Field>
          </FormSection>

          <section className="border-t border-cream-200 pt-5">
            <div className="mb-3">
              <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-gold-600">
                Eligibility configuration
              </h3>
              <p className="mt-1 text-[11px] leading-4 text-ink-500">
                Define who may be nominated for this course. Ranks and corps are
                the mandatory qualifying criteria; prerequisites are optional.
              </p>
            </div>
            <CourseEligibilityFields
              reference={reference}
              value={eligibility}
              onChange={setEligibility}
              currentCourseId={course?.id}
            />
          </section>

          <section className="border-t border-cream-200 pt-5">
            <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
              <div>
                <h3 className="text-[10px] font-semibold uppercase tracking-[0.16em] text-gold-600">
                  Learning materials
                </h3>
                <p className="mt-1 text-[11px] leading-4 text-ink-500">
                  Optional syllabus, manuals, readings, forms, or links issued
                  for the course.
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  setMaterials((current) => [...current, emptyMaterial()])
                }
                className="ocms-btn-secondary px-3 py-1.5 text-xs"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add material
              </button>
            </div>

            {materials.length === 0 ? (
              <p className="rounded-lg border border-dashed border-cream-300 bg-cream-50/50 px-4 py-3 text-center text-xs text-ink-500">
                No learning materials added.
              </p>
            ) : (
              <div className="space-y-3">
                {materials.map((material, index) => (
                  <div
                    key={material.key}
                    className="rounded-xl border border-cream-200 bg-cream-50/50 p-3"
                  >
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                        Material {index + 1}
                      </p>
                      <button
                        type="button"
                        onClick={() =>
                          setMaterials((current) =>
                            current.filter(
                              (_, entryIndex) => entryIndex !== index,
                            ),
                          )
                        }
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-ink-500 transition-colors hover:text-red-700"
                      >
                        <Trash2 className="h-3 w-3" aria-hidden="true" />
                        Remove
                      </button>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <label
                          htmlFor={`material-${material.key}-title`}
                          className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                        >
                          Title
                        </label>
                        <input
                          id={`material-${material.key}-title`}
                          value={material.title}
                          onChange={(event) =>
                            updateMaterial(index, {
                              title: event.target.value,
                            })
                          }
                          className="ocms-input"
                          placeholder="e.g. Course syllabus"
                        />
                      </div>
                      <div>
                        <label
                          htmlFor={`material-${material.key}-type`}
                          className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                        >
                          Type
                        </label>
                        <select
                          id={`material-${material.key}-type`}
                          value={material.material_type}
                          onChange={(event) =>
                            updateMaterial(index, {
                              material_type: event.target
                                .value as MaterialType,
                            })
                          }
                          className="ocms-input bg-white"
                        >
                          <option value="syllabus">Syllabus</option>
                          <option value="manual">Manual</option>
                          <option value="reading">Reading</option>
                          <option value="form">Form</option>
                          <option value="link">Link</option>
                        </select>
                      </div>
                      <div>
                        <label
                          htmlFor={`material-${material.key}-reference`}
                          className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                        >
                          Reference
                        </label>
                        <input
                          id={`material-${material.key}-reference`}
                          value={material.reference}
                          onChange={(event) =>
                            updateMaterial(index, {
                              reference: event.target.value,
                            })
                          }
                          className="ocms-input"
                          placeholder="Document number or URL"
                        />
                      </div>
                      <label className="flex items-center gap-2 self-end pb-2 text-xs text-ink-700">
                        <input
                          type="checkbox"
                          checked={material.is_required}
                          onChange={(event) =>
                            updateMaterial(index, {
                              is_required: event.target.checked,
                            })
                          }
                          className="h-4 w-4 rounded border-cream-300 accent-forest-700"
                        />
                        Required for participants
                      </label>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </form>
      )}
    </Modal>
  )
}
