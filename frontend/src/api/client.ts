import createClient, { type Middleware } from 'openapi-fetch'
import type { paths } from './schema'

// Set from login / me responses; sent on every write as the server requires.
let csrfToken: string | null = null
export function setCsrfToken(token: string | null) {
  csrfToken = token
}

const csrf: Middleware = {
  onRequest({ request }) {
    if (csrfToken && request.method !== 'GET') request.headers.set('X-CSRF-Token', csrfToken)
    return request
  },
}

// The API wraps every error as {"error": {code, message, details}}; hand callers the inner object.
const unwrapErrors: Middleware = {
  async onResponse({ response }) {
    if (response.ok || !response.headers.get('content-type')?.includes('json')) return response
    const body = await response.clone().json().catch(() => null)
    if (!body || typeof body.error !== 'object') return response
    return new Response(JSON.stringify(body.error), { status: response.status, statusText: response.statusText, headers: response.headers })
  },
}

export const api = createClient<paths>({ baseUrl: '/', credentials: 'same-origin' })
api.use(csrf)
api.use(unwrapErrors)

export type ApiError = { code: string; message: string; details?: { field: string; message: string }[] }
