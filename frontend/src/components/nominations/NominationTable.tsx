import { ArrowRight, Inbox } from 'lucide-react'

import { NominationStatusBadge } from '@/components/nominations/NominationStatusBadge'
import { EmptyState } from '@/components/EmptyState'
import { formatDateTime } from '@/lib/format'
import type { Nomination } from '@/types/workflow'

interface NominationTableProps {
  items: Nomination[]
  loading: boolean
  onSelect: (nomination: Nomination) => void
}

export function NominationTable({
  items,
  loading,
  onSelect,
}: NominationTableProps) {
  if (loading && items.length === 0) {
    return (
      <div className="px-5 py-10 text-center text-xs text-ink-500" role="status">
        Loading nominations…
      </div>
    )
  }

  if (items.length === 0) {
    return (
      <EmptyState
        icon={Inbox}
        title="No nominations in this view"
        description="Adjust the course filter or search term, or create a new nomination from the eligible officer list."
      />
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-cream-200 text-left text-xs">
        <thead className="bg-cream-50/70 text-[10px] uppercase tracking-[0.1em] text-ink-500">
          <tr>
            <th scope="col" className="px-5 py-2.5 font-semibold">
              Officer
            </th>
            <th scope="col" className="px-3 py-2.5 font-semibold">
              Course
            </th>
            <th scope="col" className="px-3 py-2.5 font-semibold">
              Status
            </th>
            <th scope="col" className="px-3 py-2.5 font-semibold">
              Nominated by
            </th>
            <th scope="col" className="px-3 py-2.5 font-semibold">
              Submitted
            </th>
            <th scope="col" className="px-3 py-2.5 font-semibold">
              Decision
            </th>
            <th scope="col" className="px-5 py-2.5 text-right font-semibold">
              <span className="sr-only">Open</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-cream-200 bg-white">
          {items.map((nomination) => (
            <tr key={nomination.id} className="hover:bg-cream-50/60">
              <td className="px-5 py-3">
                <p className="font-semibold text-forest-900">
                  {nomination.officer.rank.abbreviation}{' '}
                  {nomination.officer.full_name}
                </p>
                <p className="text-[11px] text-ink-500">
                  {nomination.officer.service_number}
                </p>
              </td>
              <td className="px-3 py-3">
                <p className="font-medium text-forest-900">
                  {nomination.course.code}
                </p>
                <p className="max-w-[220px] truncate text-[11px] text-ink-500">
                  {nomination.course.title}
                </p>
              </td>
              <td className="px-3 py-3">
                <NominationStatusBadge status={nomination.status} />
              </td>
              <td className="px-3 py-3 text-ink-600">
                {nomination.nominated_by ?? 'Not recorded'}
              </td>
              <td className="px-3 py-3 text-ink-600">
                {formatDateTime(nomination.submitted_at)}
              </td>
              <td className="px-3 py-3">
                <p className="text-ink-600">
                  {nomination.approved_by ?? 'Pending'}
                </p>
                <p className="text-[11px] text-ink-500">
                  {formatDateTime(nomination.decided_at)}
                </p>
              </td>
              <td className="px-5 py-3 text-right">
                <button
                  type="button"
                  onClick={() => onSelect(nomination)}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-forest-800 hover:text-forest-900"
                >
                  Open
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
