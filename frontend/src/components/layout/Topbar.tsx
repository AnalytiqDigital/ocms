import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
  Bell,
  ChevronRight,
  LoaderCircle,
  LogOut,
  Menu,
  ShieldCheck,
} from 'lucide-react'

import { SessionCountdown } from '@/components/security/SessionCountdown'
import { TwoFactorDialog } from '@/components/security/TwoFactorDialog'
import { useAuth } from '@/context/AuthContext'
import { findNavItem, findNavSection } from '@/config/navigation'
import {
  getDisplayName,
  getInitials,
  getPrimaryRoleName,
} from '@/lib/user'

interface TopbarProps {
  onOpenSidebar: () => void
}

export function Topbar({ onOpenSidebar }: TopbarProps) {
  const { user, logout, enrollmentRequired } = useAuth()
  const location = useLocation()
  const [isSigningOut, setIsSigningOut] = useState(false)
  const [securityOpen, setSecurityOpen] = useState(false)

  if (user === null) {
    return null
  }

  const currentItem = findNavItem(location.pathname)
  const currentSection = findNavSection(location.pathname)
  const isOfficerProfile = location.pathname.startsWith('/officers/')
  const canSeeNotifications = user.permissions.includes('notifications:read')

  async function handleSignOut() {
    setIsSigningOut(true)
    try {
      await logout()
    } finally {
      setIsSigningOut(false)
    }
  }

  return (
    <header className="sticky top-0 z-30 border-b border-cream-200 bg-cream-50/90 backdrop-blur-md">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onOpenSidebar}
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-cream-200 bg-white text-forest-800 transition-colors hover:border-gold-400 hover:bg-cream-50 lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>

        <nav
          aria-label="Breadcrumb"
          className="min-w-0 flex-1 text-xs text-ink-500"
        >
          <ol className="flex items-center gap-1.5">
            <li className="hidden font-semibold uppercase tracking-[0.14em] text-forest-800 sm:block">
              OCMS
            </li>
            <li className="hidden sm:block" aria-hidden="true">
              <ChevronRight className="h-3.5 w-3.5 text-cream-300" />
            </li>
            <li className="hidden truncate md:block">
              {currentSection?.label ?? 'Workspace'}
            </li>
            <li className="hidden md:block" aria-hidden="true">
              <ChevronRight className="h-3.5 w-3.5 text-cream-300" />
            </li>
            <li className="truncate text-[13px] font-medium text-ink-700">
              {isOfficerProfile
                ? 'Officer profile'
                : (currentItem?.label ?? 'Workspace')}
            </li>
          </ol>
        </nav>

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          {canSeeNotifications ? (
            <Link
              to="/notifications"
              className="hidden h-9 w-9 items-center justify-center rounded-full text-ink-600 transition-colors hover:bg-cream-100 hover:text-forest-800 sm:flex"
              aria-label="Open notifications"
              title="Notifications"
            >
              <Bell className="h-[18px] w-[18px]" aria-hidden="true" />
            </Link>
          ) : null}

          <SessionCountdown />

          <button
            type="button"
            onClick={() => setSecurityOpen(true)}
            className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-cream-200 bg-white text-ink-600 transition-colors hover:border-gold-400 hover:text-forest-800"
            aria-label={
              user.two_factor_enabled
                ? 'Two-factor authentication is active'
                : 'Set up two-factor authentication'
            }
            title={
              user.two_factor_enabled
                ? 'Two-factor authentication is active'
                : 'Set up two-factor authentication'
            }
          >
            <ShieldCheck
              className={`h-[18px] w-[18px] ${user.two_factor_enabled ? 'text-emerald-600' : ''}`}
              aria-hidden="true"
            />
            {enrollmentRequired && !user.two_factor_enabled ? (
              <span
                className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-cream-50 bg-amber-500"
                aria-hidden="true"
              />
            ) : null}
          </button>

          <div className="hidden h-8 w-px bg-cream-200 sm:block" aria-hidden="true" />

          <div className="flex min-w-0 items-center gap-2.5">
            <div
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-gold-500/40 bg-gold-500/15 text-[11px] font-bold tracking-wide text-forest-900"
              role="img"
              aria-label={`Signed in as ${getDisplayName(user)}`}
              title={getDisplayName(user)}
            >
              {getInitials(user.full_name)}
            </div>
            <div className="hidden min-w-0 leading-tight sm:block">
              <p className="max-w-[13rem] truncate text-[13px] font-semibold text-forest-900">
                {getDisplayName(user)}
              </p>
              <p className="max-w-[13rem] truncate text-[10px] font-medium uppercase tracking-[0.1em] text-ink-500">
                {getPrimaryRoleName(user)}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              void handleSignOut()
            }}
            disabled={isSigningOut}
            className="flex h-9 items-center gap-1.5 rounded-lg border border-cream-200 bg-white px-2.5 text-xs font-semibold text-ink-600 transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-700 disabled:cursor-not-allowed disabled:opacity-60 sm:px-3"
            aria-label="Sign out"
            title="Sign out"
          >
            {isSigningOut ? (
              <LoaderCircle
                className="h-4 w-4 animate-spin"
                aria-hidden="true"
              />
            ) : (
              <LogOut className="h-4 w-4" aria-hidden="true" />
            )}
            <span className="hidden md:inline">Sign out</span>
          </button>
        </div>
      </div>

      {securityOpen ? (
        <TwoFactorDialog onClose={() => setSecurityOpen(false)} />
      ) : null}
    </header>
  )
}
