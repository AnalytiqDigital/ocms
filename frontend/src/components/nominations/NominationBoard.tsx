import { ArrowRight, Clock3, GraduationCap, UserRound } from 'lucide-react'

import { EligibilityCategoryBadge } from '@/components/eligibility/EligibilityCategoryBadge'
import { NominationStatusBadge } from '@/components/nominations/NominationStatusBadge'
import { formatDateTime } from '@/lib/format'
import {
  NOMINATION_BOARD_COLUMNS,
  groupNominations,
} from '@/lib/nominations'
import type { Nomination } from '@/types/workflow'

interface NominationBoardProps {
  items: Nomination[]
  loading: boolean
  onSelect: (nomination: Nomination) => void
}

export function NominationBoard({
  items,
  loading,
  onSelect,
}: NominationBoardProps) {
  const grouped = groupNominations(items)

  return (
    <div className="overflow-x-auto pb-2" role="list" aria-label="Nomination workflow board">
      <div className="flex min-w-max gap-3">
        {NOMINATION_BOARD_COLUMNS.map((column) => {
          const cards = grouped[column.key] ?? []
          return (
            <section
              key={column.key}
              role="listitem"
              aria-label={`${column.label} nominations`}
              className={`flex w-[272px] shrink-0 flex-col rounded-xl border-t-2 bg-cream-50/60 ${column.tone}`}
            >
              <header className="flex items-center justify-between gap-2 px-3 pb-2 pt-3">
                <h2 className="text-[11px] font-semibold uppercase tracking-[0.1em] text-forest-900">
                  {column.label}
                </h2>
                <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-ink-600 ring-1 ring-cream-300">
                  {cards.length}
                </span>
              </header>

              <div className="flex min-h-[120px] flex-col gap-2 px-2 pb-3">
                {loading && items.length === 0 ? (
                  <p
                    className="rounded-lg border border-dashed border-cream-300 bg-white/60 px-3 py-6 text-center text-[11px] text-ink-500"
                    role="status"
                  >
                    Loading…
                  </p>
                ) : cards.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-cream-300 bg-white/40 px-3 py-6 text-center text-[11px] text-ink-500">
                    No nominations
                  </p>
                ) : (
                  cards.map((nomination) => (
                    <button
                      key={nomination.id}
                      type="button"
                      onClick={() => onSelect(nomination)}
                      className="group flex w-full flex-col gap-2 rounded-lg border border-cream-200 bg-white px-3 py-2.5 text-left shadow-sm transition-colors hover:border-gold-400"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="flex items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-500">
                            <UserRound className="h-3 w-3" aria-hidden="true" />
                            {nomination.officer.rank.abbreviation}
                          </p>
                          <p className="mt-0.5 truncate text-xs font-semibold text-forest-900">
                            {nomination.officer.full_name}
                          </p>
                          <p className="text-[11px] text-ink-500">
                            {nomination.officer.service_number}
                          </p>
                        </div>
                        <ArrowRight
                          className="mt-1 h-3.5 w-3.5 shrink-0 text-ink-500 transition-transform group-hover:translate-x-0.5 group-hover:text-forest-800"
                          aria-hidden="true"
                        />
                      </div>

                      <p className="flex items-start gap-1 text-[11px] leading-4 text-ink-600">
                        <GraduationCap
                          className="mt-0.5 h-3 w-3 shrink-0 text-forest-700"
                          aria-hidden="true"
                        />
                        <span className="truncate">
                          {nomination.course.code} — {nomination.course.title}
                        </span>
                      </p>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <NominationStatusBadge status={nomination.status} />
                        <EligibilityCategoryBadge
                          category={nomination.eligibility_category}
                        />
                      </div>

                      <div className="flex flex-wrap items-center justify-between gap-1 text-[10px] text-ink-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock3 className="h-3 w-3" aria-hidden="true" />
                          {formatDateTime(
                            nomination.submitted_at ?? nomination.created_at,
                          )}
                        </span>
                        {nomination.available_actions.length > 0 ? (
                          <span className="rounded-full bg-gold-200/40 px-1.5 py-0.5 font-semibold uppercase tracking-[0.06em] text-gold-600">
                            Action required
                          </span>
                        ) : null}
                      </div>
                    </button>
                  ))
                )}
              </div>
            </section>
          )
        })}
      </div>
    </div>
  )
}
