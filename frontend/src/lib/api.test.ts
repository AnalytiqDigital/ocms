import { describe, expect, it, vi } from 'vitest'

import {
  fetchAllPages,
  isTwoFactorRequired,
  type PagedResult,
} from '@/lib/api'
import type { LoginResponse, TwoFactorRequired } from '@/types/auth'

function page(
  items: string[],
  pageNumber: number,
  total = 5,
  pageSize = 2,
): PagedResult<string> {
  return {
    items,
    total,
    page: pageNumber,
    page_size: pageSize,
    pages: Math.ceil(total / pageSize),
  }
}

describe('fetchAllPages', () => {
  it('walks every page and concatenates the results', async () => {
    const responses = [page(['a', 'b'], 1), page(['c', 'd'], 2), page(['e'], 3)]
    const loadPage = vi.fn(async (pageNumber: number) => responses[pageNumber - 1]!)

    await expect(fetchAllPages(loadPage)).resolves.toEqual({
      items: ['a', 'b', 'c', 'd', 'e'],
      total: 5,
    })
    expect(loadPage.mock.calls.map(([pageNumber]) => pageNumber)).toEqual([
      1, 2, 3,
    ])
  })

  it('returns a single page without requesting more', async () => {
    const loadPage = vi.fn(async () => page(['only'], 1, 1, 100))

    await expect(fetchAllPages(loadPage)).resolves.toEqual({
      items: ['only'],
      total: 1,
    })
    expect(loadPage).toHaveBeenCalledTimes(1)
  })

  it('stops when the signal aborts between pages', async () => {
    const controller = new AbortController()
    const loadPage = vi.fn(async (pageNumber: number) => {
      if (pageNumber === 2) {
        controller.abort()
      }
      return page(['a', 'b'], pageNumber)
    })

    await expect(fetchAllPages(loadPage, controller.signal)).rejects.toThrow()
    expect(loadPage).toHaveBeenCalledTimes(2)
  })
})

describe('isTwoFactorRequired', () => {
  it('detects the second-factor challenge', () => {
    const challenge: TwoFactorRequired = {
      status: '2fa_required',
      challenge_token: 'token',
      expires_in: 300,
    }

    expect(isTwoFactorRequired(challenge)).toBe(true)
  })

  it('treats a completed sign-in as a session', () => {
    const signedIn = {
      access_token: 'token',
      token_type: 'bearer',
      expires_in: 900,
      idle_timeout_seconds: 900,
      two_factor_enrollment_required: false,
    } as LoginResponse

    expect(isTwoFactorRequired(signedIn)).toBe(false)
  })
})
