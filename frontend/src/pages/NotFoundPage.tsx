import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'

export function NotFoundPage() {
  return (
    <section className="mx-auto flex max-w-lg flex-col items-center px-4 py-24 text-center">
      <div className="flex h-14 w-14 items-center justify-center rounded-full bg-forest-800 text-gold-400">
        <Compass className="h-7 w-7" aria-hidden="true" />
      </div>
      <p className="ocms-eyebrow mt-6">Error 404</p>
      <h1 className="mt-2 font-display text-4xl font-semibold text-forest-900">
        Workspace not found
      </h1>
      <p className="mt-3 text-sm leading-6 text-ink-600">
        The page you requested is not part of the current OCMS navigation. Check
        the address or return to the command dashboard.
      </p>
      <Link to="/" className="ocms-btn-primary mt-6">
        Return to dashboard
      </Link>
    </section>
  )
}
