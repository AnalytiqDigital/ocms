import { Search, X } from 'lucide-react'

import { COURSE_STATUS_LABELS } from '@/lib/courses'
import type { CourseReference, CourseStatus } from '@/types/courses'

export interface CourseFilterValues {
  search: string
  status: CourseStatus | ''
  categoryId: string
}

interface CourseFiltersProps {
  reference: CourseReference | null
  values: CourseFilterValues
  onChange: (patch: Partial<CourseFilterValues>) => void
  onClear: () => void
  activeCount: number
}

export function CourseFilters({
  reference,
  values,
  onChange,
  onClear,
  activeCount,
}: CourseFiltersProps) {
  return (
    <section className="ocms-card p-4" aria-label="Course catalogue filters">
      <div className="mb-3 flex items-center justify-between gap-3">
        <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-500">
          Filter catalogue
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
        <div className="lg:col-span-6">
          <label
            htmlFor="course-search"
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
              id="course-search"
              type="search"
              value={values.search}
              onChange={(event) => onChange({ search: event.target.value })}
              placeholder="Course title, code, or organising body"
              className="ocms-input pl-9"
              autoComplete="off"
            />
          </div>
        </div>

        <div className="lg:col-span-3">
          <label
            htmlFor="course-status-filter"
            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Status
          </label>
          <select
            id="course-status-filter"
            value={values.status}
            onChange={(event) =>
              onChange({
                status: event.target.value as CourseFilterValues['status'],
              })
            }
            className="ocms-input bg-white"
          >
            <option value="">All statuses</option>
            {(reference?.statuses ?? []).map((status) => (
              <option key={status} value={status}>
                {COURSE_STATUS_LABELS[status]}
              </option>
            ))}
          </select>
        </div>

        <div className="lg:col-span-3">
          <label
            htmlFor="course-category-filter"
            className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-500"
          >
            Category
          </label>
          <select
            id="course-category-filter"
            value={values.categoryId}
            onChange={(event) => onChange({ categoryId: event.target.value })}
            className="ocms-input bg-white"
          >
            <option value="">All categories</option>
            {reference?.categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </div>
      </div>
    </section>
  )
}
