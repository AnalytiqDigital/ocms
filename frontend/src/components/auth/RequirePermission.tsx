import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ShieldX } from 'lucide-react'

import { useAuth } from '@/context/AuthContext'

interface RequirePermissionProps {
  permission: string
  children: ReactNode
}

export function RequirePermission({
  permission,
  children,
}: RequirePermissionProps) {
  const { user } = useAuth()

  if (user === null || !user.permissions.includes(permission)) {
    return (
      <section className="mx-auto max-w-lg px-4 py-20 text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-forest-800 text-gold-400">
          <ShieldX className="h-7 w-7" aria-hidden="true" />
        </div>
        <p className="ocms-eyebrow mt-6">Access control</p>
        <h1 className="mt-2 font-display text-3xl font-semibold text-forest-900">
          Access restricted
        </h1>
        <p className="mt-3 text-sm leading-6 text-ink-600">
          Your assigned role does not include the permission required for this
          workspace. Contact the system administrator if you believe this is an
          error.
        </p>
        <Link to="/" className="ocms-btn-primary mt-6">
          Return to dashboard
        </Link>
      </section>
    )
  }

  return <>{children}</>
}
