import { describe, expect, it } from 'vitest'

import {
  MIN_REFRESH_INTERVAL_MS,
  countdownTone,
  formatCountdown,
  refreshIntervalMs,
  remainingSeconds,
} from '@/lib/session'

describe('formatCountdown', () => {
  it('formats a 15 minute window', () => {
    expect(formatCountdown(900)).toBe('15:00')
  })

  it('pads minutes and seconds', () => {
    expect(formatCountdown(65)).toBe('01:05')
    expect(formatCountdown(5)).toBe('00:05')
  })

  it('clamps negative values to zero', () => {
    expect(formatCountdown(-12)).toBe('00:00')
    expect(formatCountdown(0)).toBe('00:00')
  })
})

describe('remainingSeconds', () => {
  it('counts down to the deadline', () => {
    expect(remainingSeconds(1_000_000, 970_000)).toBe(30)
  })

  it('does not return negative time', () => {
    expect(remainingSeconds(1_000_000, 1_010_000)).toBe(0)
  })

  it('returns zero without a deadline', () => {
    expect(remainingSeconds(null, Date.now())).toBe(0)
  })
})

describe('refreshIntervalMs', () => {
  it('refreshes a third of the way through a 15 minute window', () => {
    expect(refreshIntervalMs(900)).toBe(300_000)
  })

  it('never refreshes faster than the floor', () => {
    expect(refreshIntervalMs(90)).toBe(MIN_REFRESH_INTERVAL_MS)
  })
})

describe('countdownTone', () => {
  it('escalates as the window closes', () => {
    expect(countdownTone(600)).toBe('calm')
    expect(countdownTone(120)).toBe('warning')
    expect(countdownTone(60)).toBe('critical')
  })
})
