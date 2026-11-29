import { apiError } from '../api/client'

export type FieldErrors = Record<string, string>

const FALLBACK = 'Something went wrong. Please try again.'


/** Turn an openapi-fetch `error` body (or a thrown Error) into a message for the user. */
export function errorMessage(error: unknown, fallback = FALLBACK): string {
  const api = apiError(error)
  if (api?.message) return api.message
  if (error instanceof Error && error.message) return error.message
  return fallback
}

/** Map `details` [{field, message}] to { fieldName: message }; the last path segment is the camelCase field. */
export function fieldErrors(error: unknown): FieldErrors {
  const details = apiError(error)?.details
  const out: FieldErrors = {}
  if (!Array.isArray(details)) return out
  for (const d of details) {
    const path = (d as { field?: unknown }).field
    const msg = (d as { message?: unknown }).message
    if (typeof path !== 'string' || typeof msg !== 'string' || !path) continue
    const field = path.split('.').pop()!
    out[field] ??= msg
  }
  return out
}
