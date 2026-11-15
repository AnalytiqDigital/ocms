import { useEffect, useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertCircle,
  Archive,
  ArrowLeft,
  Award,
  BookOpen,
  BriefcaseBusiness,
  CalendarDays,
  GraduationCap,
  History,
  LoaderCircle,
  Mail,
  MapPin,
  Pencil,
  Phone,
  RefreshCw,
  Shield,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
  UserRoundX,
  UsersRound,
  type LucideIcon,
} from 'lucide-react'

import { EmptyState } from '@/components/EmptyState'
import { Modal } from '@/components/Modal'
import { GradeBadge } from '@/components/assessment/AssessmentBadges'
import { LegacyCertificateSection } from '@/components/legacy/LegacyCertificateSection'
import { OfficerFormDialog } from '@/components/officers/OfficerFormDialog'
import { OfficerStatusBadge } from '@/components/officers/OfficerStatusBadge'
import { PromoteOfficerDialog } from '@/components/officers/PromoteOfficerDialog'
import { useAuth } from '@/context/AuthContext'
import { ApiError } from '@/lib/api'
import { formatGradeScore, gradesApi } from '@/lib/assessment'
import {
  calculateAge,
  formatDateTime,
  formatServiceDate,
} from '@/lib/format'
import {
  buildCareerTimeline,
  personnelApi,
  type CareerEventKind,
} from '@/lib/personnel'
import { getInitials } from '@/lib/user'
import type { CourseGrade } from '@/types/assessment'
import type { OfficerDetail, OfficerPromotionResult } from '@/types/personnel'

type PageStatus = 'loading' | 'ready' | 'missing' | 'error'

const CAREER_STYLES: Record<
  CareerEventKind,
  { icon: LucideIcon; circle: string; chip: string; label: string }
> = {
  promotion: {
    icon: Award,
    circle: 'border border-gold-300 bg-gold-500/20 text-gold-600',
    chip: 'bg-gold-200/50 text-gold-600',
    label: 'Promotion',
  },
  rank: {
    icon: Shield,
    circle: 'border border-forest-700 bg-forest-800 text-gold-400',
    chip: 'bg-forest-800/10 text-forest-800',
    label: 'Rank record',
  },
  posting: {
    icon: MapPin,
    circle:
      'border border-military-400/40 bg-military-500/15 text-military-700',
    chip: 'bg-military-500/10 text-military-700',
    label: 'Posting',
  },
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

function shortCorpsName(name: string): string {
  return name.replace('Nigerian Army ', '')
}

function SectionHeader({
  icon: Icon,
  title,
  description,
}: {
  icon: LucideIcon
  title: string
  description?: string
}) {
  return (
    <header className="flex items-start justify-between gap-3 border-b border-cream-200 px-5 py-4">
      <div>
        <h2 className="text-sm font-semibold text-forest-900">{title}</h2>
        {description ? (
          <p className="mt-0.5 text-xs text-ink-500">{description}</p>
        ) : null}
      </div>
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-cream-100 text-forest-700">
        <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
      </div>
    </header>
  )
}

function InfoItem({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[10px] font-semibold uppercase tracking-[0.1em] text-ink-500">
        {label}
      </dt>
      <dd className="mt-1 break-words text-sm font-medium text-forest-900">
        {children}
      </dd>
    </div>
  )
}

function DetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 px-5 py-3">
      <dt className="text-xs text-ink-500">{label}</dt>
      <dd className="max-w-[62%] text-right text-xs font-medium text-forest-900">
        {children}
      </dd>
    </div>
  )
}

function HeroStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-forest-900 px-5 py-4">
      <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-cream-200/60">
        {label}
      </p>
      <p className="mt-1 truncate text-sm font-medium text-cream-50">{value}</p>
    </div>
  )
}

function ProfileSkeleton() {
  return (
    <div className="space-y-5" aria-hidden="true">
      <div className="h-52 animate-pulse rounded-2xl bg-forest-900/15" />
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <div className="h-56 animate-pulse rounded-xl bg-cream-100" />
          <div className="h-72 animate-pulse rounded-xl bg-cream-100" />
        </div>
        <div className="h-80 animate-pulse rounded-xl bg-cream-100" />
      </div>
    </div>
  )
}

export function OfficerProfilePage() {
  const { officerId } = useParams<{ officerId: string }>()
  const { user } = useAuth()
  const [officer, setOfficer] = useState<OfficerDetail | null>(null)
  const [status, setStatus] = useState<PageStatus>('loading')
  const [error, setError] = useState<string | null>(null)
  const [reloadToken, setReloadToken] = useState(0)
  const [editOpen, setEditOpen] = useState(false)
  const [promoteOpen, setPromoteOpen] = useState(false)
  const [promotionResult, setPromotionResult] =
    useState<OfficerPromotionResult | null>(null)
  const [archiveOpen, setArchiveOpen] = useState(false)
  const [archiveError, setArchiveError] = useState<string | null>(null)
  const [archiving, setArchiving] = useState(false)

  const canWrite = user?.permissions.includes('officers:write') ?? false
  const canReadGrades = user?.permissions.includes('grades:read') ?? false

  const [grades, setGrades] = useState<CourseGrade[] | null>(null)
  const [gradesError, setGradesError] = useState<string | null>(null)
  const [gradesAttempt, setGradesAttempt] = useState(0)

  useEffect(() => {
    if (!officerId || !canReadGrades) {
      setGrades(null)
      return
    }
    const controller = new AbortController()
    setGradesError(null)
    gradesApi
      .list(
        { officer_id: officerId, page_size: 100 },
        controller.signal,
      )
      .then((response) => {
        setGrades(response.items)
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        setGradesError(
          requestError instanceof ApiError
            ? requestError.message
            : 'Verified course grades could not be loaded.',
        )
      })
    return () => controller.abort()
  }, [officerId, canReadGrades, gradesAttempt])

  useEffect(() => {
    if (!officerId) {
      setStatus('missing')
      return
    }
    const controller = new AbortController()
    setStatus('loading')
    setError(null)
    personnelApi
      .get(officerId, controller.signal)
      .then((record) => {
        setOfficer(record)
        setStatus('ready')
      })
      .catch((requestError: unknown) => {
        if (isAbortError(requestError)) return
        if (requestError instanceof ApiError && requestError.status === 404) {
          setStatus('missing')
          return
        }
        setError(
          requestError instanceof Error
            ? requestError.message
            : 'The officer record could not be loaded.',
        )
        setStatus('error')
      })
    return () => controller.abort()
  }, [officerId, reloadToken])

  async function handleArchive() {
    if (!officer) return
    setArchiving(true)
    setArchiveError(null)
    try {
      await personnelApi.archive(officer.id)
      const updated = await personnelApi.get(officer.id)
      setOfficer(updated)
      setArchiveOpen(false)
    } catch (requestError) {
      setArchiveError(
        requestError instanceof ApiError
          ? requestError.message
          : 'The officer record could not be archived. Please try again.',
      )
    } finally {
      setArchiving(false)
    }
  }

  if (status === 'loading') {
    return (
      <div className="space-y-5">
        <p className="sr-only" role="status">
          Loading officer profile…
        </p>
        <ProfileSkeleton />
      </div>
    )
  }

  if (status === 'missing') {
    return (
      <div className="ocms-card mx-auto max-w-xl overflow-hidden">
        <EmptyState
          icon={ShieldAlert}
          title="Officer record not found"
          description="The requested service record does not exist in the registry, or it may have been removed."
          action={
            <Link to="/officers" className="ocms-btn-primary">
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Return to registry
            </Link>
          }
        />
      </div>
    )
  }

  if (status === 'error' || officer === null) {
    return (
      <div className="ocms-card mx-auto max-w-xl px-6 py-12 text-center" role="alert">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-50 text-red-700">
          <AlertCircle className="h-5 w-5" aria-hidden="true" />
        </div>
        <h1 className="mt-4 font-display text-2xl font-semibold text-forest-900">
          Profile unavailable
        </h1>
        <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-ink-600">
          {error ?? 'The officer record could not be loaded.'}
        </p>
        <div className="mt-5 flex flex-wrap justify-center gap-2">
          <button
            type="button"
            onClick={() => setReloadToken((token) => token + 1)}
            className="ocms-btn-primary"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Retry
          </button>
          <Link to="/officers" className="ocms-btn-secondary">
            Return to registry
          </Link>
        </div>
      </div>
    )
  }

  const age = calculateAge(officer.date_of_birth)
  const timeline = buildCareerTimeline(officer)

  return (
    <div className="space-y-5">
      <section className="relative overflow-hidden rounded-2xl bg-forest-900 text-cream-50 shadow-card">
        <div
          className="ocms-grid-pattern pointer-events-none absolute inset-0 opacity-60"
          aria-hidden="true"
        />
        <div className="relative flex flex-col gap-5 p-5 sm:p-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex min-w-0 items-start gap-4">
            <div
              className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full border-2 border-gold-500/50 bg-gold-500/15 font-display text-xl font-semibold tracking-wide text-gold-200"
              aria-hidden="true"
            >
              {getInitials(officer.full_name)}
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-white/10 px-2 py-0.5 text-[10px] font-bold uppercase tracking-[0.14em] text-gold-300">
                  {officer.rank.abbreviation}
                </span>
                <OfficerStatusBadge isActive={officer.is_active} onDark />
              </div>
              <h1 className="mt-2 font-display text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
                {officer.full_name}
              </h1>
              <p className="mt-1 font-mono text-[11px] uppercase tracking-[0.16em] text-cream-200/70">
                Service no. {officer.service_number} · Intake{' '}
                {officer.intake_number}
              </p>
              <p className="mt-2 text-sm text-cream-200/85">
                {officer.rank.title} · {officer.corps.code} —{' '}
                {shortCorpsName(officer.corps.name)}
                {officer.officer_type
                  ? ` · ${officer.officer_type.name}`
                  : ''}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/officers"
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/20 bg-white/10 px-4 py-2.5 text-sm font-semibold text-cream-50 transition-colors hover:bg-white/15"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              Registry
            </Link>
            {canWrite ? (
              <button
                type="button"
                onClick={() => setEditOpen(true)}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-gold-500 px-4 py-2.5 text-sm font-semibold text-forest-950 transition-colors hover:bg-gold-400"
              >
                <Pencil className="h-4 w-4" aria-hidden="true" />
                Edit record
              </button>
            ) : null}
            {canWrite && officer.is_active ? (
              <>
                <button
                  type="button"
                  onClick={() => setPromoteOpen(true)}
                  className="inline-flex items-center justify-center gap-2 rounded-lg border border-gold-400/50 bg-gold-500/15 px-4 py-2.5 text-sm font-semibold text-gold-100 transition-colors hover:bg-gold-500/25"
                >
                  <TrendingUp className="h-4 w-4" aria-hidden="true" />
                  Promote
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setArchiveError(null)
                    setArchiveOpen(true)
                  }}
                  className="inline-flex items-center justify-center gap-2 rounded-lg border border-red-300/40 bg-red-500/10 px-4 py-2.5 text-sm font-semibold text-red-100 transition-colors hover:bg-red-500/20"
                >
                  <Archive className="h-4 w-4" aria-hidden="true" />
                  Archive
                </button>
              </>
            ) : null}
          </div>
        </div>

        <div className="relative grid grid-cols-2 gap-px border-t border-white/10 bg-white/10 sm:grid-cols-4">
          <HeroStat
            label="Formation"
            value={officer.unit?.name ?? 'Unposted'}
          />
          <HeroStat
            label="Appointment"
            value={officer.current_appointment ?? 'Not recorded'}
          />
          <HeroStat
            label="Commissioned"
            value={formatServiceDate(officer.date_commissioned)}
          />
          <HeroStat
            label="Last promotion"
            value={formatServiceDate(officer.date_of_last_promotion)}
          />
        </div>
      </section>

      {promotionResult ? (
        <section
          role="status"
          className="ocms-card flex flex-col gap-3 border-l-4 border-gold-500 p-4 sm:flex-row sm:items-start sm:justify-between"
        >
          <div className="flex gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gold-500/20 text-gold-600">
              <TrendingUp className="h-[18px] w-[18px]" aria-hidden="true" />
            </span>
            <div>
              <h2 className="text-sm font-semibold text-forest-900">
                Promotion recorded
              </h2>
              <p className="mt-0.5 text-xs leading-5 text-ink-600">
                {promotionResult.previous_rank.title} to{' '}
                {promotionResult.officer.rank.title}, effective{' '}
                {formatServiceDate(promotionResult.effective_date)}. Time in
                rank reset to zero; {promotionResult.courses_reassessed} active
                course
                {promotionResult.courses_reassessed === 1 ? '' : 's'} rechecked.
              </p>
              {promotionResult.newly_eligible_courses.length > 0 ? (
                <p className="mt-1 text-xs leading-5 text-ink-600">
                  Newly eligible for:{' '}
                  <span className="font-semibold text-forest-900">
                    {promotionResult.newly_eligible_courses
                      .map((course) => course.code)
                      .join(', ')}
                  </span>
                </p>
              ) : (
                <p className="mt-1 text-xs leading-5 text-ink-500">
                  No new course eligibilities were flagged.
                </p>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={() => setPromotionResult(null)}
            className="self-start text-[11px] font-semibold text-ink-500 underline underline-offset-2 transition-colors hover:text-forest-800"
          >
            Dismiss
          </button>
        </section>
      ) : null}

      <div className="grid gap-5 xl:grid-cols-3">
        <div className="space-y-5 xl:col-span-2">
          <section
            className="ocms-card overflow-hidden"
            aria-labelledby="personal-information"
          >
            <div id="personal-information">
              <SectionHeader
                icon={UsersRound}
                title="Personal information"
                description="Identity, contact, and demographic details"
              />
            </div>
            <dl className="grid gap-x-6 gap-y-5 px-5 py-5 sm:grid-cols-2">
              <InfoItem label="Date of birth">
                {formatServiceDate(officer.date_of_birth)}
                {age !== null ? (
                  <span className="ml-1 text-xs font-normal text-ink-500">
                    ({age} years)
                  </span>
                ) : null}
              </InfoItem>
              <InfoItem label="Gender">
                {officer.gender === 'male'
                  ? 'Male'
                  : officer.gender === 'female'
                    ? 'Female'
                    : 'Not recorded'}
              </InfoItem>
              <InfoItem label="State of origin">
                {officer.state_of_origin ?? 'Not recorded'}
              </InfoItem>
              <InfoItem label="Nationality">{officer.nationality}</InfoItem>
              <InfoItem label="Email address">
                {officer.email ? (
                  <a
                    href={`mailto:${officer.email}`}
                    className="inline-flex items-center gap-1.5 transition-colors hover:text-gold-600"
                  >
                    <Mail
                      className="h-3.5 w-3.5 shrink-0 text-ink-500"
                      aria-hidden="true"
                    />
                    {officer.email}
                  </a>
                ) : (
                  'Not recorded'
                )}
              </InfoItem>
              <InfoItem label="Telephone">
                {officer.phone ? (
                  <a
                    href={`tel:${officer.phone}`}
                    className="inline-flex items-center gap-1.5 transition-colors hover:text-gold-600"
                  >
                    <Phone
                      className="h-3.5 w-3.5 shrink-0 text-ink-500"
                      aria-hidden="true"
                    />
                    {officer.phone}
                  </a>
                ) : (
                  'Not recorded'
                )}
              </InfoItem>
              <InfoItem label="Date commissioned">
                {formatServiceDate(officer.date_commissioned)}
              </InfoItem>
              <InfoItem label="Date of last promotion">
                {formatServiceDate(officer.date_of_last_promotion)}
              </InfoItem>
            </dl>
          </section>

          <section
            className="ocms-card overflow-hidden"
            aria-labelledby="career-timeline"
          >
            <div id="career-timeline">
              <SectionHeader
                icon={History}
                title="Career timeline"
                description="Commissioning, promotions, and postings held on record"
              />
            </div>
            {timeline.length === 0 ? (
              <EmptyState
                compact
                icon={History}
                title="No career history recorded"
                description="Rank, promotion, and posting entries will appear here as the service record is maintained."
              />
            ) : (
              <ol className="px-5 py-5">
                {timeline.map((event, index) => {
                  const style = CAREER_STYLES[event.kind]
                  const Icon = style.icon
                  return (
                    <li
                      key={event.id}
                      className="relative flex gap-3 pb-5 last:pb-0"
                    >
                      <div className="flex flex-col items-center">
                        <span
                          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${style.circle}`}
                        >
                          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                        </span>
                        {index < timeline.length - 1 ? (
                          <span
                            className="mt-1 w-px flex-1 bg-cream-300"
                            aria-hidden="true"
                          />
                        ) : null}
                      </div>
                      <div className="min-w-0 flex-1 pt-0.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-gold-600">
                            {formatServiceDate(event.date)}
                          </p>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[9px] font-semibold uppercase tracking-[0.08em] ${style.chip}`}
                          >
                            {style.label}
                          </span>
                        </div>
                        <p className="mt-1 text-sm font-semibold text-forest-900">
                          {event.title}
                        </p>
                        <p className="text-xs leading-5 text-ink-600">
                          {event.description}
                        </p>
                        {event.meta ? (
                          <p className="mt-0.5 text-[11px] text-ink-500">
                            {event.meta}
                          </p>
                        ) : null}
                      </div>
                    </li>
                  )
                })}
              </ol>
            )}
          </section>

          <section
            className="ocms-card overflow-hidden"
            aria-labelledby="qualifications"
          >
            <div id="qualifications">
              <SectionHeader
                icon={GraduationCap}
                title="Qualifications"
                description="Academic and professional qualifications on record"
              />
            </div>
            {officer.qualifications.length === 0 ? (
              <EmptyState
                compact
                icon={GraduationCap}
                title="No qualifications recorded"
                description="Academic and professional qualifications will be listed here once added to the service record."
              />
            ) : (
              <ul className="divide-y divide-cream-200">
                {officer.qualifications.map((qualification) => (
                  <li
                    key={qualification.id}
                    className="flex items-start gap-3 px-5 py-4"
                  >
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-cream-100 text-forest-700">
                      <GraduationCap
                        className="h-4 w-4"
                        aria-hidden="true"
                      />
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-forest-900">
                        {qualification.qualification}
                        {qualification.field_of_study
                          ? ` · ${qualification.field_of_study}`
                          : ''}
                      </p>
                      <p className="text-xs text-ink-600">
                        {qualification.institution}
                        {qualification.year_obtained
                          ? ` · ${qualification.year_obtained}`
                          : ''}
                      </p>
                      {qualification.grade ? (
                        <p className="mt-0.5 text-[11px] text-ink-500">
                          Grade: {qualification.grade}
                        </p>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <LegacyCertificateSection officerId={officer.id} canWrite={canWrite} />

          <section
            className="ocms-card overflow-hidden"
            aria-labelledby="course-history"
          >            <div id="course-history">
              <SectionHeader
                icon={BookOpen}
                title="Course history"
                description="Nominations, attendance, and completions"
              />
            </div>
            <div className="flex flex-col items-center px-6 py-10 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-full border border-cream-200 bg-cream-50 text-forest-700">
                <BookOpen className="h-5 w-5" aria-hidden="true" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-forest-900">
                Course history not yet connected
              </h3>
              <p className="mt-1.5 max-w-md text-xs leading-5 text-ink-600">
                The full nomination and attendance timeline will appear here
                once the training record history is connected. Verified course
                grades are listed below.
              </p>
              <Link to="/courses" className="ocms-btn-secondary mt-4">
                Open courses workspace
              </Link>
            </div>
          </section>

          {canReadGrades ? (
            <section
              className="ocms-card overflow-hidden"
              aria-labelledby="course-grades"
            >
              <div id="course-grades">
                <SectionHeader
                  icon={Award}
                  title="Course grades"
                  description="Verified final results recorded on completed courses"
                />
              </div>
              {gradesError ? (
                <div className="px-5 py-8 text-center" role="alert">
                  <p className="text-xs text-ink-600">{gradesError}</p>
                  <button
                    type="button"
                    onClick={() => setGradesAttempt((value) => value + 1)}
                    className="ocms-btn-secondary mt-3 px-3 py-1.5 text-xs"
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Retry
                  </button>
                </div>
              ) : grades === null ? (
                <div
                  className="flex items-center justify-center gap-2 px-5 py-8 text-xs text-ink-500"
                  role="status"
                >
                  <LoaderCircle
                    className="h-3.5 w-3.5 animate-spin"
                    aria-hidden="true"
                  />
                  Loading verified grades…
                </div>
              ) : grades.length === 0 ? (
                <EmptyState
                  compact
                  icon={Award}
                  title="No verified grades recorded"
                  description="Grades appear here once an authorised officer records a final result against a completed course."
                />
              ) : (
                <ul className="divide-y divide-cream-200">
                  {grades.map((grade) => (
                    <li
                      key={grade.id}
                      className="flex items-start gap-3 px-5 py-4"
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gold-200/50 text-gold-600">
                        <Award className="h-4 w-4" aria-hidden="true" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-semibold text-forest-900">
                            {grade.course.code}
                          </p>
                          <GradeBadge grade={grade.grade} />
                          <span className="text-[11px] font-medium text-ink-600">
                            {formatGradeScore(grade.score)}
                          </span>
                        </div>
                        <p className="text-xs text-ink-600">
                          {grade.course.title}
                        </p>
                        <p className="mt-0.5 text-[11px] text-ink-500">
                          Verified {formatDateTime(grade.verified_at)}
                          {grade.verified_by ? ` · ${grade.verified_by}` : ''}
                        </p>
                        {grade.remarks ? (
                          <p className="mt-1 text-[11px] leading-5 text-ink-600">
                            {grade.remarks}
                          </p>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ) : null}
        </div>

        <aside className="space-y-5">
          <section
            className="ocms-card overflow-hidden"
            aria-labelledby="service-record"
          >
            <div id="service-record">
              <SectionHeader
                icon={BriefcaseBusiness}
                title="Service record"
                description="Current posting and record metadata"
              />
            </div>
            <dl className="divide-y divide-cream-200">
              <DetailRow label="Intake number">
                {officer.intake_number}
              </DetailRow>
              <DetailRow label="Rank">
                {officer.rank.title} ({officer.rank.abbreviation})
              </DetailRow>
              <DetailRow label="Corps">
                {officer.corps.code} · {shortCorpsName(officer.corps.name)}
              </DetailRow>
              <DetailRow label="Officer type">
                {officer.officer_type
                  ? `${officer.officer_type.code} · ${officer.officer_type.name}`
                  : 'Not recorded'}
              </DetailRow>
              <DetailRow label="Department">
                {officer.department?.name ?? 'Not assigned'}
              </DetailRow>
              <DetailRow label="Formation">
                {officer.unit?.name ?? 'Unposted'}
              </DetailRow>
              <DetailRow label="Appointment">
                {officer.current_appointment ?? 'Not recorded'}
              </DetailRow>
              <DetailRow label="Created">
                {formatDateTime(officer.created_at)}
              </DetailRow>
              <DetailRow label="Last updated">
                {formatDateTime(officer.updated_at)}
              </DetailRow>
              {officer.deactivated_at ? (
                <DetailRow label="Archived">
                  {formatDateTime(officer.deactivated_at)}
                </DetailRow>
              ) : null}
            </dl>
            <p className="border-t border-cream-200 bg-cream-50/60 px-5 py-3 font-mono text-[10px] uppercase tracking-[0.08em] text-ink-500">
              Record {officer.id.slice(0, 8)}
            </p>
          </section>

          <section className="ocms-card flex gap-3 p-4">
            <ShieldCheck
              className="mt-0.5 h-4 w-4 shrink-0 text-gold-600"
              aria-hidden="true"
            />
            <div>
              <h2 className="text-xs font-semibold text-forest-900">
                Historical record protection
              </h2>
              <p className="mt-1 text-[11px] leading-5 text-ink-600">
                Rank, promotion, and posting updates are appended to career
                history. Prior entries are never overwritten when current
                service details change.
              </p>
            </div>
          </section>

          {!officer.is_active ? (
            <section className="flex gap-3 rounded-xl border border-cream-300 bg-cream-100/70 p-4">
              <UserRoundX
                className="mt-0.5 h-4 w-4 shrink-0 text-ink-500"
                aria-hidden="true"
              />
              <div>
                <h2 className="text-xs font-semibold text-forest-900">
                  Archived record
                </h2>
                <p className="mt-1 text-[11px] leading-5 text-ink-600">
                  This officer is no longer active. Career and service history
                  remain available. Reactivation is handled by registry
                  administration.
                </p>
              </div>
            </section>
          ) : null}

          <section className="ocms-card flex gap-3 p-4">
            <CalendarDays
              className="mt-0.5 h-4 w-4 shrink-0 text-gold-600"
              aria-hidden="true"
            />
            <div>
              <h2 className="text-xs font-semibold text-forest-900">
                Next training step
              </h2>
              <p className="mt-1 text-[11px] leading-5 text-ink-600">
                Course eligibility screening uses rank, corps, officer type,
                and prerequisites configured against the course in the Courses
                module.
              </p>
            </div>
          </section>
        </aside>
      </div>

      {editOpen ? (
        <OfficerFormDialog
          mode="edit"
          officer={officer}
          onClose={() => setEditOpen(false)}
          onSaved={(saved) => {
            setOfficer(saved)
            setEditOpen(false)
          }}
        />
      ) : null}

      {promoteOpen ? (
        <PromoteOfficerDialog
          officer={officer}
          onClose={() => setPromoteOpen(false)}
          onPromoted={(result) => {
            setOfficer(result.officer)
            setPromotionResult(result)
            setPromoteOpen(false)
          }}
        />
      ) : null}

      {archiveOpen ? (
        <Modal
          title="Archive officer record"
          eyebrow="Personnel registry"
          width="md"
          onClose={() => setArchiveOpen(false)}
          footer={
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setArchiveOpen(false)}
                className="ocms-btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => {
                  void handleArchive()
                }}
                disabled={archiving}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-red-700 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {archiving ? (
                  <LoaderCircle
                    className="h-4 w-4 animate-spin"
                    aria-hidden="true"
                  />
                ) : (
                  <Archive className="h-4 w-4" aria-hidden="true" />
                )}
                Archive officer
              </button>
            </div>
          }
        >
          <div className="space-y-3 text-sm leading-6 text-ink-600">
            <p>
              <span className="font-semibold text-forest-900">
                {officer.full_name}
              </span>{' '}
              will be marked inactive and removed from active duty lists. The
              current posting will be closed as of today.
            </p>
            <p>
              Career history, promotions, postings, and qualifications are
              preserved in full. This action does not delete the service
              record.
            </p>
            {archiveError ? (
              <p
                role="alert"
                className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"
              >
                {archiveError}
              </p>
            ) : null}
          </div>
        </Modal>
      ) : null}
    </div>
  )
}
