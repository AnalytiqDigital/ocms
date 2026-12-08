import { NavLink } from 'react-router-dom'
import { X } from 'lucide-react'

import { BrandMark } from '@/components/BrandMark'
import { useAuth } from '@/context/AuthContext'
import { visibleNavSections } from '@/config/navigation'

interface SidebarProps {
  open: boolean
  onClose: () => void
}

export function Sidebar({ open, onClose }: SidebarProps) {
  const { user } = useAuth()
  const sections = visibleNavSections(user?.permissions ?? [])

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-50 flex w-72 max-w-[85vw] flex-col border-r border-white/5 bg-forest-950 transition-transform duration-300 ease-out lg:translate-x-0 ${
        open ? 'visible translate-x-0' : 'invisible -translate-x-full lg:visible'
      }`}
      aria-label="Sidebar navigation"
    >
      <div className="flex h-20 shrink-0 items-center gap-3 border-b border-white/10 px-5">
        <BrandMark className="h-10 w-10 shrink-0" />
        <div className="min-w-0 flex-1">
          <p className="font-display text-[17px] font-semibold uppercase leading-tight tracking-[0.16em] text-cream-50">
            Nigerian Army
          </p>
          <p className="mt-0.5 text-[8px] font-semibold uppercase leading-[1.35] tracking-[0.12em] text-gold-400">
            Officers Courses Management
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="flex h-8 w-8 items-center justify-center rounded-md text-cream-200/60 transition-colors hover:bg-white/10 hover:text-cream-50 lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-[18px] w-[18px]" aria-hidden="true" />
        </button>
      </div>

      <nav
        className="sidebar-scroll flex-1 overflow-y-auto px-3 py-5"
        aria-label="Primary"
      >
        {sections.map((section) => (
          <div key={section.label} className="mb-6 last:mb-0">
            <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-cream-200/40">
              {section.label}
            </p>
            <ul className="space-y-0.5">
              {section.items.map((item) => {
                const Icon = item.icon
                return (
                  <li key={item.to}>
                    <NavLink
                      to={item.to}
                      end={item.to === '/'}
                      onClick={onClose}
                      className={({ isActive }) =>
                        `group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors ${
                          isActive
                            ? 'bg-white/[0.08] text-cream-50'
                            : 'text-cream-200/70 hover:bg-white/[0.04] hover:text-cream-50'
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          {isActive ? (
                            <span
                              className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r bg-gold-400"
                              aria-hidden="true"
                            />
                          ) : null}
                          <Icon
                            className={`h-[18px] w-[18px] shrink-0 transition-colors ${
                              isActive
                                ? 'text-gold-400'
                                : 'text-cream-200/50 group-hover:text-cream-100'
                            }`}
                            aria-hidden="true"
                          />
                          <span className="truncate">{item.label}</span>
                        </>
                      )}
                    </NavLink>
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="shrink-0 border-t border-white/10 px-5 py-4">
        <div className="flex items-center justify-between gap-3 text-[9px] font-semibold uppercase tracking-[0.18em] text-cream-200/40">
          <span>For official use only</span>
          <span className="rounded border border-white/10 px-1.5 py-0.5 text-cream-200/50">
            Alpha
          </span>
        </div>
      </div>
    </aside>
  )
}
