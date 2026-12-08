import {
  useEffect,
  useId,
  useState,
  type FormEvent,
  type ReactNode,
} from 'react'
import {
  History,
  LoaderCircle,
  Plus,
  Save,
  Trash2,
  UserPlus,
} from 'lucide-react'

import { Modal } from '@/components/Modal'
import { ApiError, fetchAllPages } from '@/lib/api'
import { courseApi } from '@/lib/courses'
import { personnelApi } from '@/lib/personnel'
import type { CourseSummary } from '@/types/courses'
import type {
  OfficerCreateInput,
  OfficerDetail,
  OfficerUpdateInput,
  PersonnelReference,
  PriorCompletedCourseInput,
  QualificationInput,
} from '@/types/personnel'

interface OfficerFormDialogProps {
  mode: 'create' | 'edit'
  officer?: OfficerDetail
  reference?: PersonnelReference | null
  onClose: () => void
  onSaved: (officer: OfficerDetail) => void
}

interface FormState {
  service_number: string
  intake_number: string
  first_name: string
  middle_name: string
  last_name: string
  email: string
  phone: string
  gender: '' | 'male' | 'female'
  date_of_birth: string
  state_of_origin: string
  nationality: string
  rank_id: string
  corps_id: string
  officer_type_id: string
  department_id: string
  unit_id: string
  current_appointment: string
  date_commissioned: string
  date_of_last_promotion: string
  effective_date: string
  promotion_type: 'substantive' | 'acting' | 'brevet'
  promotion_authority: string
}

interface QualificationDraft {
  qualification: string
  field_of_study: string
  institution: string
  year_obtained: string
  grade: string
}

interface PriorCourseDraft extends PriorCompletedCourseInput {
  grade: string
}

function todayIso(): string {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000)
    .toISOString()
    .slice(0, 10)
}

function emptyQualification(): QualificationDraft {
  return {
    qualification: '',
    field_of_study: '',
    institution: '',
    year_obtained: '',
    grade: '',
  }
}

function buildInitialState(officer?: OfficerDetail): FormState {
  return {
    service_number: officer?.service_number ?? '',
    intake_number: officer?.intake_number ?? '',
    first_name: officer?.first_name ?? '',
    middle_name: officer?.middle_name ?? '',
    last_name: officer?.last_name ?? '',
    email: officer?.email ?? '',
    phone: officer?.phone ?? '',
    gender: officer?.gender ?? '',
    date_of_birth: officer?.date_of_birth ?? '',
    state_of_origin: officer?.state_of_origin ?? '',
    nationality: officer?.nationality ?? 'Nigerian',
    rank_id: officer?.rank.id ?? '',
    corps_id: officer?.corps.id ?? '',
    officer_type_id: officer?.officer_type?.id ?? '',
    department_id: officer?.department?.id ?? '',
    unit_id: officer?.unit?.id ?? '',
    current_appointment: officer?.current_appointment ?? '',
    date_commissioned: officer?.date_commissioned ?? '',
    date_of_last_promotion: officer?.date_of_last_promotion ?? '',
    effective_date: todayIso(),
    promotion_type: 'substantive',
    promotion_authority: '',
  }
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

const INTAKE_PATTERN = /^[A-Z0-9][A-Z0-9/-]{1,49}$/

function buildUpdatePayload(
  form: FormState,
  officer: OfficerDetail,
): OfficerUpdateInput {
  const payload: OfficerUpdateInput = {}
  const serviceNumber = form.service_number.trim().toUpperCase()
  if (serviceNumber !== officer.service_number) {
    payload.service_number = serviceNumber
  }
  const intakeNumber = form.intake_number.trim().toUpperCase()
  if (intakeNumber !== officer.intake_number) {
    payload.intake_number = intakeNumber
  }
  if (form.first_name.trim() !== officer.first_name) {
    payload.first_name = form.first_name.trim()
  }
  if (form.middle_name.trim() !== (officer.middle_name ?? '')) {
    payload.middle_name = form.middle_name.trim() || null
  }
  if (form.last_name.trim() !== officer.last_name) {
    payload.last_name = form.last_name.trim()
  }
  const email = form.email.trim().toLowerCase()
  if (email !== (officer.email ?? '').toLowerCase()) {
    payload.email = email || null
  }
  if (form.phone.trim() !== (officer.phone ?? '')) {
    payload.phone = form.phone.trim() || null
  }
  if (form.gender !== (officer.gender ?? '')) {
    payload.gender = form.gender || null
  }
  if (form.date_of_birth !== (officer.date_of_birth ?? '')) {
    payload.date_of_birth = form.date_of_birth || null
  }
  if (form.state_of_origin.trim() !== (officer.state_of_origin ?? '')) {
    payload.state_of_origin = form.state_of_origin.trim() || null
  }
  const nationality = form.nationality.trim()
  if (nationality && nationality !== officer.nationality) {
    payload.nationality = nationality
  }
  if (form.rank_id !== officer.rank.id) {
    payload.rank_id = form.rank_id
  }
  if (form.corps_id !== officer.corps.id) {
    payload.corps_id = form.corps_id
  }
  if (form.officer_type_id !== (officer.officer_type?.id ?? '')) {
    payload.officer_type_id = form.officer_type_id || null
  }
  if (form.department_id !== (officer.department?.id ?? '')) {
    payload.department_id = form.department_id || null
  }
  if (form.unit_id !== (officer.unit?.id ?? '')) {
    payload.unit_id = form.unit_id || null
  }
  if (form.current_appointment.trim() !== (officer.current_appointment ?? '')) {
    payload.current_appointment = form.current_appointment.trim() || null
  }
  if (form.date_commissioned !== (officer.date_commissioned ?? '')) {
    payload.date_commissioned = form.date_commissioned || null
  }
  if (form.date_of_last_promotion !== (officer.date_of_last_promotion ?? '')) {
    payload.date_of_last_promotion = form.date_of_last_promotion || null
  }

  const rankChanged = form.rank_id !== officer.rank.id
  const postingChanged =
    form.unit_id !== (officer.unit?.id ?? '') ||
    form.current_appointment.trim() !== (officer.current_appointment ?? '')

  if (rankChanged || postingChanged) {
    payload.effective_date = form.effective_date
  }
  if (rankChanged) {
    payload.promotion_type = form.promotion_type
    payload.promotion_authority = form.promotion_authority.trim() || null
  }

  return payload
}

function buildCreatePayload(
  form: FormState,
  qualifications: QualificationDraft[],
  priorCourses: PriorCourseDraft[],
): OfficerCreateInput {
  const qualificationPayload: QualificationInput[] = qualifications
    .filter((entry) =>
      Boolean(
        entry.qualification.trim() ||
          entry.institution.trim() ||
          entry.field_of_study.trim() ||
          entry.year_obtained.trim() ||
          entry.grade.trim(),
      ),
    )
    .map((entry) => ({
      qualification: entry.qualification.trim(),
      field_of_study: entry.field_of_study.trim() || null,
      institution: entry.institution.trim(),
      year_obtained: entry.year_obtained.trim()
        ? Number(entry.year_obtained)
        : null,
      grade: entry.grade.trim() || null,
    }))

  return {
    service_number: form.service_number.trim().toUpperCase(),
    intake_number: form.intake_number.trim().toUpperCase(),
    first_name: form.first_name.trim(),
    middle_name: form.middle_name.trim() || null,
    last_name: form.last_name.trim(),
    email: form.email.trim().toLowerCase() || null,
    phone: form.phone.trim() || null,
    gender: form.gender || null,
    date_of_birth: form.date_of_birth || null,
    state_of_origin: form.state_of_origin.trim() || null,
    nationality: form.nationality.trim() || 'Nigerian',
    rank_id: form.rank_id,
    corps_id: form.corps_id,
    officer_type_id: form.officer_type_id || null,
    department_id: form.department_id || null,
    unit_id: form.unit_id || null,
    current_appointment: form.current_appointment.trim() || null,
    date_commissioned: form.date_commissioned || null,
    date_of_last_promotion: form.date_of_last_promotion || null,
    qualifications: qualificationPayload,
    prior_completed_courses: priorCourses.map((entry) => ({
      course_id: entry.course_id,
      completion_date: entry.completion_date,
      grade: entry.grade.trim() || null,
    })),
  }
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
    <fieldset className="border-t border-cream-200 pt-5 first:border-t-0 first:pt-0">
      <legend className="text-[10px] font-semibold uppercase tracking-[0.16em] text-gold-600">
        {title}
      </legend>
      {description ? (
        <p className="mt-1 text-[11px] leading-4 text-ink-500">
          {description}
        </p>
      ) : null}
      <div className="mt-3 grid gap-4 sm:grid-cols-2">{children}</div>
    </fieldset>
  )
}

export function OfficerFormDialog({
  mode,
  officer,
  reference: providedReference,
  onClose,
  onSaved,
}: OfficerFormDialogProps) {
  const formId = useId()
  const [form, setForm] = useState<FormState>(() => buildInitialState(officer))
  const [qualifications, setQualifications] = useState<QualificationDraft[]>(
    [],
  )
  const [courses, setCourses] = useState<CourseSummary[]>([])
  const [coursesLoading, setCoursesLoading] = useState(false)
  const [coursesError, setCoursesError] = useState<string | null>(null)
  const [courseLoadAttempt, setCourseLoadAttempt] = useState(0)
  const [priorCourses, setPriorCourses] = useState<PriorCourseDraft[]>([])
  const [reference, setReference] = useState<PersonnelReference | null>(
    providedReference ?? null,
  )
  const [referenceError, setReferenceError] = useState<string | null>(null)
  const [referenceAttempt, setReferenceAttempt] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (reference) {
      return
    }
    const controller = new AbortController()
    setReferenceError(null)
    personnelApi
      .reference(controller.signal)
      .then((data) => {
        setReference(data)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setReferenceError(
          requestError instanceof Error
            ? requestError.message
            : 'Personnel reference data could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [reference, referenceAttempt])

  useEffect(() => {
    if (mode !== 'create') {
      return
    }
    const controller = new AbortController()
    setCoursesLoading(true)
    setCoursesError(null)
    fetchAllPages(
      (page) =>
        courseApi.list({ page, page_size: 100 }, controller.signal),
      controller.signal,
    )
      .then(({ items }) => setCourses(items))
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setCoursesError(
          requestError instanceof Error
            ? requestError.message
            : 'The course catalogue could not be loaded.',
        )
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setCoursesLoading(false)
        }
      })
    return () => controller.abort()
  }, [mode, courseLoadAttempt])

  const activeOfficer = mode === 'edit' ? officer : undefined
  const updatePayload = activeOfficer
    ? buildUpdatePayload(form, activeOfficer)
    : null
  const isDirty =
    mode === 'create' || !updatePayload
      ? true
      : Object.keys(updatePayload).length > 0

  const rankChanged = Boolean(
    activeOfficer && form.rank_id !== activeOfficer.rank.id,
  )
  const postingChanged = Boolean(
    activeOfficer &&
      (form.unit_id !== (activeOfficer.unit?.id ?? '') ||
        form.current_appointment.trim() !==
          (activeOfficer.current_appointment ?? '')),
  )
  const needsEffectiveDate = rankChanged || postingChanged

  function update(patch: Partial<FormState>) {
    setForm((current) => ({ ...current, ...patch }))
  }

  function eligibleCoursesForCorps(corpsId: string): CourseSummary[] {
    return courses.filter((course) =>
      course.eligibility?.eligible_corps.some(
        (eligibleCorps) => eligibleCorps.id === corpsId,
      ),
    )
  }

  function updateCorps(corpsId: string) {
    update({ corps_id: corpsId })
    const eligibleCourseIds = new Set(
      eligibleCoursesForCorps(corpsId).map((course) => course.id),
    )
    setPriorCourses((current) =>
      current.filter((entry) => eligibleCourseIds.has(entry.course_id)),
    )
  }

  function togglePriorCourse(courseId: string, checked: boolean) {
    setPriorCourses((current) => {
      if (!checked) {
        return current.filter((entry) => entry.course_id !== courseId)
      }
      if (current.some((entry) => entry.course_id === courseId)) {
        return current
      }
      return [
        ...current,
        { course_id: courseId, completion_date: '', grade: '' },
      ]
    })
  }

  function updatePriorCourse(
    courseId: string,
    patch: Partial<PriorCourseDraft>,
  ) {
    setPriorCourses((current) =>
      current.map((entry) =>
        entry.course_id === courseId ? { ...entry, ...patch } : entry,
      ),
    )
  }

  function updateQualification(
    index: number,
    patch: Partial<QualificationDraft>,
  ) {
    setQualifications((current) =>
      current.map((entry, entryIndex) =>
        entryIndex === index ? { ...entry, ...patch } : entry,
      ),
    )
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)

    if (
      !form.service_number.trim() ||
      !form.intake_number.trim() ||
      !form.first_name.trim() ||
      !form.last_name.trim() ||
      !form.rank_id ||
      !form.corps_id
    ) {
      setError(
        'Service number, intake number, first name, surname, rank, and corps are required.',
      )
      return
    }
    if (!INTAKE_PATTERN.test(form.intake_number.trim().toUpperCase())) {
      setError(
        'Intake number may only contain letters, digits, slashes, and hyphens.',
      )
      return
    }
    if (!form.nationality.trim()) {
      setError('Nationality is required.')
      return
    }

    if (mode === 'create') {
      if (priorCourses.some((entry) => !entry.completion_date)) {
        setError('Enter a completion date for each previously completed course.')
        return
      }
      const incomplete = qualifications.find((entry) => {
        const hasContent = Boolean(
          entry.qualification.trim() ||
            entry.institution.trim() ||
            entry.field_of_study.trim() ||
            entry.year_obtained.trim() ||
            entry.grade.trim(),
        )
        return (
          hasContent &&
          (!entry.qualification.trim() || !entry.institution.trim())
        )
      })
      if (incomplete) {
        setError(
          'Each qualification needs a qualification name and an institution, or remove the incomplete row.',
        )
        return
      }
    }

    setSubmitting(true)
    try {
      if (mode === 'create') {
        const saved = await personnelApi.create(
          buildCreatePayload(form, qualifications, priorCourses),
        )
        onSaved(saved)
        return
      }

      if (!activeOfficer || !updatePayload) {
        setError('The officer record could not be loaded for editing.')
        return
      }
      if (Object.keys(updatePayload).length === 0) {
        onClose()
        return
      }
      const saved = await personnelApi.update(activeOfficer.id, updatePayload)
      onSaved(saved)
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The officer record could not be saved. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  const maxDate = todayIso()

  return (
    <Modal
      title={mode === 'create' ? 'Register officer' : 'Edit service record'}
      eyebrow="Personnel registry"
      description={
        mode === 'create'
          ? 'Create a new personnel record. The commissioning rank and initial posting are written to career history automatically.'
          : 'Update current service details. Rank, promotion, and posting changes are appended to career history, never overwritten.'
      }
      width="xl"
      onClose={onClose}
      footer={
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-ink-500">
            Fields marked <span className="text-red-600">*</span> are required.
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
              disabled={!reference || submitting || !isDirty}
              className="ocms-btn-primary"
            >
              {submitting ? (
                <LoaderCircle
                  className="h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
              ) : mode === 'create' ? (
                <UserPlus className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Save className="h-4 w-4" aria-hidden="true" />
              )}
              {mode === 'create' ? 'Register officer' : 'Save changes'}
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
            Loading ranks, corps, and formations…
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
            title="Identity"
            description="Personal details carried on the officer's service record."
          >
            <Field id="officer-service-number" label="Service number" required>
              <input
                id="officer-service-number"
                value={form.service_number}
                onChange={(event) =>
                  update({ service_number: event.target.value.toUpperCase() })
                }
                className="ocms-input font-mono uppercase"
                placeholder="e.g. N/1234"
                autoComplete="off"
                required
              />
            </Field>
            <Field
              id="officer-intake-number"
              label="Intake number"
              hint="Commissioning or enlistment intake, e.g. NA/DSSC/45."
              required
            >
              <input
                id="officer-intake-number"
                value={form.intake_number}
                onChange={(event) =>
                  update({ intake_number: event.target.value.toUpperCase() })
                }
                className="ocms-input font-mono uppercase"
                placeholder="e.g. NA/DSSC/45"
                autoComplete="off"
                required
              />
            </Field>
            <Field id="officer-gender" label="Gender">
              <select
                id="officer-gender"
                value={form.gender}
                onChange={(event) =>
                  update({
                    gender: event.target.value as FormState['gender'],
                  })
                }
                className="ocms-input bg-white"
              >
                <option value="">Not recorded</option>
                <option value="male">Male</option>
                <option value="female">Female</option>
              </select>
            </Field>
            <Field id="officer-first-name" label="First name" required>
              <input
                id="officer-first-name"
                value={form.first_name}
                onChange={(event) => update({ first_name: event.target.value })}
                className="ocms-input"
                autoComplete="given-name"
                required
              />
            </Field>
            <Field id="officer-middle-name" label="Middle name">
              <input
                id="officer-middle-name"
                value={form.middle_name}
                onChange={(event) =>
                  update({ middle_name: event.target.value })
                }
                className="ocms-input"
                autoComplete="additional-name"
              />
            </Field>
            <Field id="officer-last-name" label="Surname" required>
              <input
                id="officer-last-name"
                value={form.last_name}
                onChange={(event) => update({ last_name: event.target.value })}
                className="ocms-input"
                autoComplete="family-name"
                required
              />
            </Field>
            <Field id="officer-date-of-birth" label="Date of birth">
              <input
                id="officer-date-of-birth"
                type="date"
                max={maxDate}
                value={form.date_of_birth}
                onChange={(event) =>
                  update({ date_of_birth: event.target.value })
                }
                className="ocms-input bg-white"
              />
            </Field>
            <Field id="officer-state-of-origin" label="State of origin">
              <input
                id="officer-state-of-origin"
                value={form.state_of_origin}
                onChange={(event) =>
                  update({ state_of_origin: event.target.value })
                }
                className="ocms-input"
              />
            </Field>
            <Field id="officer-nationality" label="Nationality" required>
              <input
                id="officer-nationality"
                value={form.nationality}
                onChange={(event) =>
                  update({ nationality: event.target.value })
                }
                className="ocms-input"
                required
              />
            </Field>
          </FormSection>

          <FormSection
            title="Contact"
            description="Used for nominations, course notifications, and correspondence."
          >
            <Field id="officer-email" label="Email address">
              <input
                id="officer-email"
                type="email"
                value={form.email}
                onChange={(event) => update({ email: event.target.value })}
                className="ocms-input"
                autoComplete="email"
              />
            </Field>
            <Field id="officer-phone" label="Telephone">
              <input
                id="officer-phone"
                type="tel"
                value={form.phone}
                onChange={(event) => update({ phone: event.target.value })}
                className="ocms-input"
                autoComplete="tel"
              />
            </Field>
          </FormSection>

          <FormSection
            title="Service appointment"
            description="Current rank, corps, and posting within the Nigerian Army."
          >
            <Field id="officer-form-rank" label="Rank" required>
              <select
                id="officer-form-rank"
                value={form.rank_id}
                onChange={(event) => update({ rank_id: event.target.value })}
                className="ocms-input bg-white"
                required
              >
                <option value="">Select rank</option>
                {[...reference.ranks].reverse().map((rank) => (
                  <option key={rank.id} value={rank.id}>
                    {rank.abbreviation} · {rank.title}
                  </option>
                ))}
              </select>
            </Field>
            <Field id="officer-form-corps" label="Corps" required>
              <select
                id="officer-form-corps"
                value={form.corps_id}
                onChange={(event) => updateCorps(event.target.value)}
                className="ocms-input bg-white"
                required
              >
                <option value="">Select corps</option>
                {reference.corps.map((corps) => (
                  <option key={corps.id} value={corps.id}>
                    {corps.code} ·{' '}
                    {corps.name.replace('Nigerian Army ', '')}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              id="officer-form-type"
              label="Officer type"
              hint="Commissioning or enlistment cadre used by course eligibility rules."
            >
              <select
                id="officer-form-type"
                value={form.officer_type_id}
                onChange={(event) =>
                  update({ officer_type_id: event.target.value })
                }
                className="ocms-input bg-white"
              >
                <option value="">Not recorded</option>
                {reference.officer_types.map((officerType) => (
                  <option key={officerType.id} value={officerType.id}>
                    {officerType.code} · {officerType.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field id="officer-department" label="Department">
              <select
                id="officer-department"
                value={form.department_id}
                onChange={(event) =>
                  update({ department_id: event.target.value })
                }
                className="ocms-input bg-white"
              >
                <option value="">No department</option>
                {reference.departments.map((department) => (
                  <option key={department.id} value={department.id}>
                    {department.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field id="officer-form-unit" label="Formation / unit">
              <select
                id="officer-form-unit"
                value={form.unit_id}
                onChange={(event) => update({ unit_id: event.target.value })}
                className="ocms-input bg-white"
              >
                <option value="">Unposted</option>
                {reference.units.map((unit) => (
                  <option key={unit.id} value={unit.id}>
                    {unit.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              id="officer-appointment"
              label="Current appointment"
              className="sm:col-span-2"
            >
              <input
                id="officer-appointment"
                value={form.current_appointment}
                onChange={(event) =>
                  update({ current_appointment: event.target.value })
                }
                className="ocms-input"
                placeholder="e.g. Directing Staff, Command and Staff College"
              />
            </Field>
            <Field id="officer-commissioned" label="Date commissioned">
              <input
                id="officer-commissioned"
                type="date"
                max={maxDate}
                value={form.date_commissioned}
                onChange={(event) =>
                  update({ date_commissioned: event.target.value })
                }
                className="ocms-input bg-white"
              />
            </Field>
            <Field id="officer-last-promotion" label="Date of last promotion">
              <input
                id="officer-last-promotion"
                type="date"
                max={maxDate}
                value={form.date_of_last_promotion}
                onChange={(event) =>
                  update({ date_of_last_promotion: event.target.value })
                }
                className="ocms-input bg-white"
              />
            </Field>

            {needsEffectiveDate ? (
              <section className="rounded-xl border border-gold-200 bg-gold-200/20 p-4 sm:col-span-2">
                <div className="flex items-start gap-2">
                  <History
                    className="mt-0.5 h-4 w-4 shrink-0 text-gold-600"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="text-xs font-semibold text-forest-900">
                      Career history update
                    </p>
                    <p className="mt-0.5 text-[11px] leading-4 text-ink-600">
                      Changing the rank, formation, or appointment appends a
                      new career entry. Existing rank, promotion, and posting
                      records are preserved.
                    </p>
                  </div>
                </div>
                <div className="mt-3 grid gap-4 sm:grid-cols-2">
                  <Field
                    id="officer-effective-date"
                    label="Effective date"
                    required
                  >
                    <input
                      id="officer-effective-date"
                      type="date"
                      max={maxDate}
                      value={form.effective_date}
                      onChange={(event) =>
                        update({ effective_date: event.target.value })
                      }
                      className="ocms-input bg-white"
                      required
                    />
                  </Field>
                  {rankChanged ? (
                    <>
                      <Field
                        id="officer-promotion-type"
                        label="Promotion type"
                        required
                      >
                        <select
                          id="officer-promotion-type"
                          value={form.promotion_type}
                          onChange={(event) =>
                            update({
                              promotion_type: event.target
                                .value as FormState['promotion_type'],
                            })
                          }
                          className="ocms-input bg-white"
                        >
                          <option value="substantive">Substantive</option>
                          <option value="acting">Acting</option>
                          <option value="brevet">Brevet</option>
                        </select>
                      </Field>
                      <Field
                        id="officer-promotion-authority"
                        label="Promotion authority"
                        className="sm:col-span-2"
                      >
                        <input
                          id="officer-promotion-authority"
                          value={form.promotion_authority}
                          onChange={(event) =>
                            update({
                              promotion_authority: event.target.value,
                            })
                          }
                          className="ocms-input"
                          placeholder="e.g. Army Council approval reference"
                        />
                      </Field>
                    </>
                  ) : null}
                </div>
              </section>
            ) : null}
          </FormSection>

          {mode === 'create' ? (
            <FormSection
              title="Previously completed core courses"
              description="Select courses eligible for the officer's Corps. Add a completion date for each selected course; grade is optional."
            >
              <div className="space-y-3 sm:col-span-2">
                {!form.corps_id ? (
                  <p className="rounded-lg border border-dashed border-cream-300 bg-cream-50/50 px-4 py-4 text-center text-xs text-ink-500">
                    Select the officer's Corps to see eligible courses.
                  </p>
                ) : coursesLoading ? (
                  <p className="py-4 text-center text-xs text-ink-500">
                    Loading Corps-eligible courses…
                  </p>
                ) : coursesError ? (
                  <div
                    role="alert"
                    className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs leading-5 text-red-800"
                  >
                    <p>{coursesError}</p>
                    <button
                      type="button"
                      onClick={() =>
                        setCourseLoadAttempt((attempt) => attempt + 1)
                      }
                      className="mt-2 font-semibold underline underline-offset-2"
                    >
                      Retry course catalogue
                    </button>
                  </div>
                ) : eligibleCoursesForCorps(form.corps_id).length === 0 ? (
                  <p className="rounded-lg border border-dashed border-cream-300 bg-cream-50/50 px-4 py-4 text-center text-xs text-ink-500">
                    No courses are currently configured for this Corps.
                  </p>
                ) : (
                  eligibleCoursesForCorps(form.corps_id).map((course) => {
                    const selectedCourse = priorCourses.find(
                      (entry) => entry.course_id === course.id,
                    )
                    const courseId = `prior-course-${course.id}`
                    return (
                      <div
                        key={course.id}
                        className="rounded-lg border border-cream-200 bg-cream-50/50 p-3"
                      >
                        <label
                          htmlFor={courseId}
                          className="flex cursor-pointer items-start gap-3"
                        >
                          <input
                            id={courseId}
                            type="checkbox"
                            checked={Boolean(selectedCourse)}
                            onChange={(event) =>
                              togglePriorCourse(course.id, event.target.checked)
                            }
                            className="mt-0.5 h-4 w-4 accent-forest-700"
                          />
                          <span>
                            <span className="block text-xs font-semibold text-forest-900">
                              {course.code} · {course.title}
                            </span>
                            <span className="mt-0.5 block text-[11px] text-ink-500">
                              {course.category.name}
                            </span>
                          </span>
                        </label>
                        {selectedCourse ? (
                          <div className="mt-3 grid gap-3 sm:grid-cols-2 sm:pl-7">
                            <Field
                              id={`${courseId}-date`}
                              label="Completion date"
                              required
                            >
                              <input
                                id={`${courseId}-date`}
                                type="date"
                                max={maxDate}
                                required
                                value={selectedCourse.completion_date}
                                onChange={(event) =>
                                  updatePriorCourse(course.id, {
                                    completion_date: event.target.value,
                                  })
                                }
                                className="ocms-input bg-white"
                              />
                            </Field>
                            <Field
                              id={`${courseId}-grade`}
                              label="Grade (optional)"
                            >
                              <input
                                id={`${courseId}-grade`}
                                maxLength={20}
                                value={selectedCourse.grade}
                                onChange={(event) =>
                                  updatePriorCourse(course.id, {
                                    grade: event.target.value,
                                  })
                                }
                                className="ocms-input"
                              />
                            </Field>
                          </div>
                        ) : null}
                      </div>
                    )
                  })
                )}
              </div>
            </FormSection>
          ) : null}

          {mode === 'create' ? (
            <FormSection
              title="Qualifications"
              description="Optional academic or professional qualifications for this officer."
            >
              <div className="space-y-3 sm:col-span-2">
                {qualifications.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-cream-300 bg-cream-50/50 px-4 py-4 text-center text-xs text-ink-500">
                    No qualifications added.
                  </p>
                ) : (
                  qualifications.map((entry, index) => (
                    <div
                      key={index}
                      className="rounded-lg border border-cream-200 bg-cream-50/50 p-3"
                    >
                      <div className="mb-2 flex items-center justify-between">
                        <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500">
                          Qualification {index + 1}
                        </p>
                        <button
                          type="button"
                          onClick={() =>
                            setQualifications((current) =>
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
                        <div className="sm:col-span-2">
                          <label
                            htmlFor={`qualification-${index}-name`}
                            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                          >
                            Qualification
                          </label>
                          <input
                            id={`qualification-${index}-name`}
                            value={entry.qualification}
                            onChange={(event) =>
                              updateQualification(index, {
                                qualification: event.target.value,
                              })
                            }
                            className="ocms-input"
                            placeholder="e.g. Bachelor of Science"
                          />
                        </div>
                        <div>
                          <label
                            htmlFor={`qualification-${index}-field`}
                            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                          >
                            Field of study
                          </label>
                          <input
                            id={`qualification-${index}-field`}
                            value={entry.field_of_study}
                            onChange={(event) =>
                              updateQualification(index, {
                                field_of_study: event.target.value,
                              })
                            }
                            className="ocms-input"
                          />
                        </div>
                        <div>
                          <label
                            htmlFor={`qualification-${index}-institution`}
                            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                          >
                            Institution
                          </label>
                          <input
                            id={`qualification-${index}-institution`}
                            value={entry.institution}
                            onChange={(event) =>
                              updateQualification(index, {
                                institution: event.target.value,
                              })
                            }
                            className="ocms-input"
                          />
                        </div>
                        <div>
                          <label
                            htmlFor={`qualification-${index}-year`}
                            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                          >
                            Year obtained
                          </label>
                          <input
                            id={`qualification-${index}-year`}
                            type="number"
                            min={1940}
                            max={2100}
                            value={entry.year_obtained}
                            onChange={(event) =>
                              updateQualification(index, {
                                year_obtained: event.target.value,
                              })
                            }
                            className="ocms-input"
                          />
                        </div>
                        <div>
                          <label
                            htmlFor={`qualification-${index}-grade`}
                            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500"
                          >
                            Grade
                          </label>
                          <input
                            id={`qualification-${index}-grade`}
                            value={entry.grade}
                            onChange={(event) =>
                              updateQualification(index, {
                                grade: event.target.value,
                              })
                            }
                            className="ocms-input"
                          />
                        </div>
                      </div>
                    </div>
                  ))
                )}
                <button
                  type="button"
                  onClick={() =>
                    setQualifications((current) => [
                      ...current,
                      emptyQualification(),
                    ])
                  }
                  className="ocms-btn-secondary"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Add qualification
                </button>
              </div>
            </FormSection>
          ) : null}
        </form>
      )}
    </Modal>
  )
}
