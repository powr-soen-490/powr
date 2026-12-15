// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  AccessRequestsApiError,
  submitAccessRequest,
  type AccessRequestForm,
} from './accessRequests'

const FORM: AccessRequestForm = {
  name: 'John Pappas',
  email: 'john@mykonos.example.com',
  restaurant_name: 'Mykonos Grill',
  city: 'Montreal',
  pos: 'other',
  website: null,
  note: null,
  company_fax: '',
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('submitAccessRequest', () => {
  it('posts the form to the public endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 202 }))
    vi.stubGlobal('fetch', fetchMock)

    await submitAccessRequest(FORM)

    expect(fetchMock).toHaveBeenCalledWith('/api/access-requests', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(FORM),
    })
  })

  it('throws when the server refuses the request', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 422 })))

    await expect(submitAccessRequest(FORM)).rejects.toBeInstanceOf(AccessRequestsApiError)
  })
})
