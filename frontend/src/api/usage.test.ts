// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { afterEach, describe, expect, it, vi } from 'vitest'
import { SERVER_ERROR } from './client'
import { getUsageOverview, recalculateUsage, UsageApiError, type UsageOverview } from './usage'

const EMPTY: UsageOverview = {
  history_start: null,
  history_end: null,
  run: null,
  coverage: null,
  ingredients: [],
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('getUsageOverview', () => {
  it('reads the overview with the session cookie', async () => {
    const fetchMock = vi.fn().mockResolvedValue(Response.json(EMPTY))
    vi.stubGlobal('fetch', fetchMock)

    expect(await getUsageOverview()).toEqual(EMPTY)
    expect(fetchMock).toHaveBeenCalledWith('/api/usage', {
      method: 'GET',
      credentials: 'include',
    })
  })

  it('hides server error details', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(Response.json({ detail: 'boom' }, { status: 500 })),
    )

    const read = getUsageOverview()

    await expect(read).rejects.toBeInstanceOf(UsageApiError)
    await expect(read).rejects.toThrow(SERVER_ERROR)
  })
})

describe('recalculateUsage', () => {
  it('asks the server to recalculate', async () => {
    const fetchMock = vi.fn().mockResolvedValue(Response.json({ rows: 12 }))
    vi.stubGlobal('fetch', fetchMock)

    expect(await recalculateUsage()).toEqual({ rows: 12 })
    expect(fetchMock).toHaveBeenCalledWith('/api/usage/recompute', {
      method: 'POST',
      credentials: 'include',
    })
  })

  it('shows why a kitchen manager is refused', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(Response.json({ detail: 'Only owners can do this.' }, { status: 403 })),
    )

    await expect(recalculateUsage()).rejects.toThrow('Only owners can do this.')
  })
})
