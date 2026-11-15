import { useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { ShieldAlert } from 'lucide-react'

import { Sidebar } from '@/components/layout/Sidebar'
import { Topbar } from '@/components/layout/Topbar'
import { useAuth } from '@/context/AuthContext'

export function AppLayout() {
  const { enrollmentRequired } = useAuth()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const location = useLocation()

  useEffect(() => {
    setSidebarOpen(false)
  }, [location.pathname])

  useEffect(() => {
    if (!sidebarOpen) {
      return
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSidebarOpen(false)
      }
    }
    const desktopQuery = window.matchMedia('(min-width: 1024px)')
    const handleViewportChange = () => {
      if (desktopQuery.matches) {
        setSidebarOpen(false)
      }
    }

    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', handleKeyDown)
    desktopQuery.addEventListener('change', handleViewportChange)

    return () => {
      document.body.style.overflow = previousOverflow
      window.removeEventListener('keydown', handleKeyDown)
      desktopQuery.removeEventListener('change', handleViewportChange)
    }
  }, [sidebarOpen])

  return (
    <div className="min-h-svh bg-cream-50">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      {sidebarOpen ? (
        <button
          type="button"
          className="fixed inset-0 z-40 bg-forest-950/50 backdrop-blur-[2px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation overlay"
        />
      ) : null}

      <div className="flex min-h-svh flex-col lg:pl-72">
        <Topbar onOpenSidebar={() => setSidebarOpen(true)} />
        <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-8">
          {enrollmentRequired ? (
            <div
              role="alert"
              className="mb-5 flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-900"
            >
              <ShieldAlert
                className="mt-0.5 h-5 w-5 shrink-0 text-amber-600"
                aria-hidden="true"
              />
              <p>
                <span className="font-semibold">
                  Two-factor enrolment is required for this account.
                </span>{' '}
                Open the shield in the top bar and scan the QR code with your
                authenticator app. Command functions stay locked until
                enrolment is complete.
              </p>
            </div>
          ) : null}
          <Outlet />
        </main>
        <footer className="mx-auto flex w-full max-w-[1600px] items-center justify-between px-4 pb-5 text-[10px] uppercase tracking-[0.16em] text-ink-500/70 sm:px-6 lg:px-8">
          <span>Nigerian Army · OCMS</span>
          <span>Personnel phase</span>
        </footer>
      </div>
    </div>
  )
}
