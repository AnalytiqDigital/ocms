import { Clock3 } from 'lucide-react'

import { useAuth } from '@/context/AuthContext'
import { countdownTone, formatCountdown } from '@/lib/session'

const TONE_CLASSES = {
  calm: 'border-cream-200 bg-white text-ink-600 hover:border-gold-400 hover:text-forest-800',
  warning: 'border-amber-300 bg-amber-50 text-amber-800 hover:border-amber-400',
  critical: 'border-red-300 bg-red-50 text-red-700 hover:border-red-400',
} as const

export function SessionCountdown() {
  const { secondsRemaining, idleTimeoutSeconds, extendSession } = useAuth()
  const tone = countdownTone(secondsRemaining)
  const minutes = Math.round(idleTimeoutSeconds / 60)

  return (
    <button
      type="button"
      onClick={() => {
        void extendSession()
      }}
      className={`hidden h-9 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-semibold tabular-nums transition-colors sm:flex ${TONE_CLASSES[tone]}`}
      aria-label={`Session expires in ${formatCountdown(secondsRemaining)}. Activate to extend.`}
      title={`Session closes after ${minutes} minutes of inactivity. Click to extend now.`}
    >
      <Clock3 className="h-4 w-4" aria-hidden="true" />
      <span>{formatCountdown(secondsRemaining)}</span>
    </button>
  )
}
