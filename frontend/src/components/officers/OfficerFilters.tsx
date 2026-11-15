import { Search, X } from 'lucide-react'

import type { PersonnelReference } from '@/types/personnel'

export interface OfficerFilterValues {
  search: string
  rankId: string
  corpsId: string
  unitId: string
  status: '' | 'active' | 'inactive'
}

interface OfficerFiltersProps {
  reference: PersonnelReference | null
  values: OfficerFilterValues
  onChange: (patch: Partial<OfficerFilterValues>) => void
  onClear: () => void
  activeCount: number
}

export function OfficerFilters({
  reference,
  values,
  onChange,
  onClear,
  activeCount,
}: OfficerFiltersProps) {
  return (
    <section
      className="ocms-card p-4"
      aria-label="Officer registry filters"
    >
      <div className="mb-3 flex items-center justify-between gap-3">
        <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-500">
          Filter registry
        </p>
        {activeCount > 0 ? (
          <button
            type="button"
            onClick={onClear}
            className="inline-flex items-center gap-1 text-xs font-semibold text-forest-700 transition-colors hover:text-gold-600"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            Clear filters
          </button>
        ) : null}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <label
            htmlFor="officer-search"
            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Search
          </label>
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500/60"
              aria-hidden="true"
            />
            <input
              id="officer-search"
              type="search"
              value={values.search}
              onChange={(event) => onChange({ search: event.target.value })}
              placeholder="Service no., intake no., name or email"
              className="ocms-input pl-9"
              autoComplete="off"
            />
          </div>
        </div>

        <div className="lg:col-span-2">
          <label
            htmlFor="officer-rank"
            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Rank
          </label>
          <select
            id="officer-rank"
            value={values.rankId}
            onChange={(event) => onChange({ rankId: event.target.value })}
            className="ocms-input bg-white"
          >
            <option value="">All ranks</option>
            {reference?.ranks.map((rank) => (
              <option key={rank.id} value={rank.id}>
                {rank.abbreviation} · {rank.title}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <label
            htmlFor="officer-corps"
            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Corps
          </label>
          <select
            id="officer-corps"
            value={values.corpsId}
            onChange={(event) => onChange({ corpsId: event.target.value })}
            className="ocms-input bg-white"
          >
            <option value="">All corps</option>
            {reference?.corps.map((corps) => (
              <option key={corps.id} value={corps.id}>
                {corps.code} · {corps.name.replace('Nigerian Army ', '')}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <label
            htmlFor="officer-unit"
            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Formation
          </label>
          <select
            id="officer-unit"
            value={values.unitId}
            onChange={(event) => onChange({ unitId: event.target.value })}
            className="ocms-input bg-white"
          >
            <option value="">All formations</option>
            {reference?.units.map((unit) => (
              <option key={unit.id} value={unit.id}>
                {unit.name}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-2">
          <label
            htmlFor="officer-status"
            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Status
          </label>
          <select
            id="officer-status"
            value={values.status}
            onChange={(event) =>
              onChange({
                status: event.target.value as OfficerFilterValues['status'],
              })
            }
            className="ocms-input bg-white"
          >
            <option value="">All statuses</option>
            <option value="active">Active only</option>
            <option value="inactive">Archived only</option>
          </select>
        </div>
      </div>
    </section>
  )
}
