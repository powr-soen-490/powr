// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { afterEach, describe, expect, it, vi } from 'vitest'
import { NETWORK_ERROR, readDetail, send } from './client'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('send', () => {
  it('sends JSON with the session cookie', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
    vi.stubGlobal('fetch', fetchMock)

    const response = await send('POST', '/api/x', { a: 1 }, (m) => new Error(m))

    expect(response.status).toBe(204)
    expect(fetchMock).toHaveBeenCalledWith('/api/x', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: '{"a":1}',
    })
  })

  it("throws the caller's error type when the server can't be reached", async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    class MyError extends Error {}

    const sent = send('GET', '/api/x', undefined, (m) => new MyError(m))

    await expect(sent).rejects.toBeInstanceOf(MyError)
    await expect(sent).rejects.toThrow(NETWORK_ERROR)
  })
})

describe('readDetail', () => {
  it('reads a FastAPI detail message', async () => {
    expect(await readDetail(Response.json({ detail: 'Weak password' }))).toBe('Weak password')
  })

  it('returns null for other bodies', async () => {
    expect(await readDetail(Response.json({ detail: [{ msg: 'x' }] }))).toBeNull()
    expect(await readDetail(new Response('not json'))).toBeNull()
  })
})
