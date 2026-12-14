// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

// The one place that talks to the backend: base URL, session cookie, JSON body, and the
// messages shown when the server can't be reached or fails. api/auth.ts and api/pos.ts build
// on it and only word their own errors.

export const API_BASE_URL: string = import.meta.env.VITE_API_URL ?? ''

export const NETWORK_ERROR = 'Could not reach the server. Check your connection and try again.'
export const SERVER_ERROR = 'Something went wrong on our side. Try again in a moment.'

// Sends a request with the session cookie and returns the response, whatever its status.
// When the server can't be reached, throws the error `networkError` builds, so each caller
// keeps its own error type.
export async function send(
  method: string,
  path: string,
  body: unknown,
  networkError: (message: string) => Error,
): Promise<Response> {
  try {
    return await fetch(`${API_BASE_URL}${path}`, {
      method,
      credentials: 'include',
      ...(body === undefined
        ? {}
        : {
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
          }),
    })
  } catch {
    throw networkError(NETWORK_ERROR)
  }
}

// The `detail` message of a FastAPI error response, or null when there is none.
export async function readDetail(response: Response): Promise<string | null> {
  try {
    const body: unknown = await response.json()
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      return body.detail
    }
  } catch {
    // Not JSON; fall through.
  }
  return null
}
