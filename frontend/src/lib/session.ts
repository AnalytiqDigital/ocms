/**
 * Client-side view of the server session policy.
 *
 * The server is authoritative: the idle window is measured from the token's
 * `iat` and extended only by /auth/session/refresh. These helpers keep the
 * countdown and refresh cadence in sync with that model.
 */

export const DEFAULT_IDLE_SECONDS = 15 * 60
export const MIN_REFRESH_INTERVAL_MS = 60_000

export function refreshIntervalMs(idleTimeoutSeconds: number): number {
  return Math.max(
    MIN_REFRESH_INTERVAL_MS,
    (idleTimeoutSeconds * 1000) / 3,
  )
}

export function remainingSeconds(deadline: number | null, now: number): number {
  if (deadline === null) {
    return 0
  }
  return Math.max(0, Math.floor((deadline - now) / 1000))
}

export function formatCountdown(totalSeconds: number): string {
  const clamped = Math.max(0, Math.floor(totalSeconds))
  const minutes = Math.floor(clamped / 60)
  const seconds = clamped % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}

/** The countdown turns amber inside two minutes and red inside one. */
export function countdownTone(totalSeconds: number): 'calm' | 'warning' | 'critical' {
  if (totalSeconds <= 60) {
    return 'critical'
  }
  if (totalSeconds <= 120) {
    return 'warning'
  }
  return 'calm'
}
