import { LoaderCircle } from 'lucide-react'

import { BrandMark } from '@/components/BrandMark'

export function FullPageLoader() {
  return (
    <div
      className="flex min-h-svh flex-col items-center justify-center gap-5 bg-forest-950 text-cream-100"
      role="status"
      aria-live="polite"
    >
      <BrandMark className="h-14 w-14" />
      <div className="flex items-center gap-2.5 text-sm text-cream-200/80">
        <LoaderCircle className="h-4 w-4 animate-spin text-gold-400" />
        Verifying secure session
      </div>
    </div>
  )
}
