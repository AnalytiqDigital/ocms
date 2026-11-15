import { Link, useLocation } from 'react-router-dom'

import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import { findNavItem, findNavSection } from '@/config/navigation'

export function ModulePage() {
  const location = useLocation()
  const item = findNavItem(location.pathname)
  const section = findNavSection(location.pathname)

  if (!item) {
    return null
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={section?.label ?? 'Workspace'}
        title={item.label}
        description={item.description}
        actions={
          <span className="inline-flex items-center gap-2 rounded-lg border border-cream-200 bg-white px-3 py-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-600">
            <span
              className="h-1.5 w-1.5 rounded-full bg-gold-500"
              aria-hidden="true"
            />
            Foundation phase
          </span>
        }
      />

      <section className="ocms-card overflow-hidden">
        <EmptyState
          icon={item.icon}
          title={`${item.label} workspace provisioned`}
          description="Navigation, layout, and role-based access are in place. Operational records and workflows will be added when this module is implemented in a later phase."
          action={
            <Link to="/" className="ocms-btn-secondary">
              Return to dashboard
            </Link>
          }
        />
        <div className="border-t border-cream-200 bg-cream-50/60 px-5 py-3 text-[10px] font-medium uppercase tracking-[0.12em] text-ink-500">
          Access guard · {item.permission}
        </div>
      </section>
    </div>
  )
}
