import { Link } from 'react-router-dom'
import { ChevronRight, UsersRound } from 'lucide-react'

import { OfficerStatusBadge } from '@/components/officers/OfficerStatusBadge'
import { getInitials } from '@/lib/user'
import type { OfficerSummary } from '@/types/personnel'

interface OfficerTableProps {
  officers: OfficerSummary[]
  loading?: boolean
}

function shortCorpsName(name: string): string {
  return name.replace('Nigerian Army ', '')
}

function OfficerAvatar({ name }: { name: string }) {
  return (
    <span
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-gold-500/40 bg-gold-500/15 text-[11px] font-bold tracking-wide text-forest-900"
      aria-hidden="true"
    >
      {getInitials(name)}
    </span>
  )
}

function TableSkeleton() {
  return (
    <div className="space-y-3 p-5" aria-hidden="true">
      {[0, 1, 2, 3, 4, 5].map((row) => (
        <div key={row} className="flex items-center gap-4">
          <div className="h-9 w-9 animate-pulse rounded-full bg-cream-100" />
          <div className="flex-1 space-y-2">
            <div className="h-3 w-1/3 animate-pulse rounded bg-cream-100" />
            <div className="h-2.5 w-1/4 animate-pulse rounded bg-cream-100" />
          </div>
          <div className="hidden h-3 w-20 animate-pulse rounded bg-cream-100 sm:block" />
          <div className="hidden h-3 w-16 animate-pulse rounded bg-cream-100 md:block" />
          <div className="h-5 w-16 animate-pulse rounded-full bg-cream-100" />
        </div>
      ))}
    </div>
  )
}

export function OfficerTable({ officers, loading = false }: OfficerTableProps) {
  if (loading) {
    return (
      <div role="status" aria-label="Loading officer records">
        <TableSkeleton />
        <span className="sr-only">Loading officer records…</span>
      </div>
    )
  }

  return (
    <>
      <div className="hidden overflow-x-auto lg:block">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b border-cream-200 bg-cream-50/70 text-[10px] uppercase tracking-[0.12em] text-ink-500">
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Service no.
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Intake
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Officer
              </th>
              <th scope="col" className="whitespace-nowrap px-5 py-3 font-semibold">
                Rank
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Corps
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Current posting
              </th>
              <th scope="col" className="px-5 py-3 font-semibold">
                Status
              </th>
              <th scope="col" className="px-2 py-3">
                <span className="sr-only">Open profile</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-cream-200/80">
            {officers.map((officer) => (
              <tr
                key={officer.id}
                className="transition-colors hover:bg-cream-50/70"
              >
                <td className="whitespace-nowrap px-5 py-3.5 font-mono text-[11px] font-medium tracking-tight text-ink-700">
                  {officer.service_number}
                </td>
                <td className="whitespace-nowrap px-5 py-3.5 font-mono text-[11px] tracking-tight text-ink-600">
                  {officer.intake_number}
                </td>
                <td className="px-5 py-3.5">
                  <Link
                    to={`/officers/${officer.id}`}
                    className="group flex items-center gap-3"
                  >
                    <OfficerAvatar name={officer.full_name} />
                    <span className="min-w-0">
                      <span className="block truncate text-[13px] font-semibold text-forest-900 transition-colors group-hover:text-gold-600">
                        {officer.full_name}
                      </span>
                      <span className="block max-w-[15rem] truncate text-[11px] text-ink-500">
                        {officer.email ?? 'No email on record'}
                      </span>
                    </span>
                  </Link>
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <p className="text-xs font-semibold text-forest-900">
                    {officer.rank.abbreviation}
                  </p>
                  <p className="max-w-[11rem] truncate text-[11px] text-ink-500">
                    {officer.rank.title}
                  </p>
                </td>
                <td className="px-5 py-3.5">
                  <p className="text-xs font-medium text-forest-900">
                    {officer.corps.code}
                  </p>
                  <p className="max-w-[12rem] truncate text-[11px] text-ink-500">
                    {shortCorpsName(officer.corps.name)}
                  </p>
                  {officer.officer_type ? (
                    <p className="mt-1 inline-flex max-w-[12rem] items-center gap-1 rounded bg-cream-100 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.06em] text-ink-600">
                      <span className="text-forest-800">
                        {officer.officer_type.code}
                      </span>
                      <span className="truncate">
                        {officer.officer_type.name}
                      </span>
                    </p>
                  ) : null}
                </td>
                <td className="px-5 py-3.5">
                  <p className="max-w-[14rem] truncate text-xs font-medium text-forest-900">
                    {officer.unit?.name ?? 'Unposted'}
                  </p>
                  <p className="max-w-[14rem] truncate text-[11px] text-ink-500">
                    {officer.current_appointment ?? 'No appointment recorded'}
                  </p>
                </td>
                <td className="whitespace-nowrap px-5 py-3.5">
                  <OfficerStatusBadge isActive={officer.is_active} />
                </td>
                <td className="px-2 py-3.5">
                  <Link
                    to={`/officers/${officer.id}`}
                    aria-label={`Open profile for ${officer.full_name}`}
                    className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-500 transition-colors hover:bg-cream-100 hover:text-forest-800"
                  >
                    <ChevronRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="divide-y divide-cream-200 lg:hidden">
        {officers.map((officer) => (
          <li key={officer.id}>
            <Link
              to={`/officers/${officer.id}`}
              className="flex items-start gap-3 px-4 py-4 transition-colors hover:bg-cream-50/70"
            >
              <OfficerAvatar name={officer.full_name} />
              <div className="min-w-0 flex-1">
                <div className="flex items-start justify-between gap-2">
                  <p className="truncate text-sm font-semibold text-forest-900">
                    {officer.full_name}
                  </p>
                  <OfficerStatusBadge isActive={officer.is_active} />
                </div>
                <p className="mt-0.5 font-mono text-[10px] uppercase tracking-wide text-ink-500">
                  {officer.service_number} · Intake {officer.intake_number}
                </p>
                <p className="mt-2 text-xs text-ink-700">
                  {officer.rank.abbreviation} · {officer.corps.code} ·{' '}
                  {shortCorpsName(officer.corps.name)}
                </p>
                {officer.officer_type ? (
                  <p className="mt-0.5 text-[11px] text-ink-500">
                    Officer type: {officer.officer_type.name}
                  </p>
                ) : null}
                <p className="mt-0.5 flex items-center gap-1 text-[11px] text-ink-500">
                  <UsersRound className="h-3 w-3" aria-hidden="true" />
                  {officer.unit?.name ?? 'Unposted'}
                  {officer.current_appointment
                    ? ` — ${officer.current_appointment}`
                    : ''}
                </p>
              </div>
              <ChevronRight
                className="mt-1 h-4 w-4 shrink-0 text-cream-300"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}
