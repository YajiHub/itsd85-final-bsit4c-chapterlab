import { useQuery } from '@tanstack/react-query'
import { api, apiError, type ApiError } from '../api/client'
import type { components } from '../api/schema'

export type Pack = components['schemas']['PackOut']
export type Attempt = components['schemas']['AttemptOut']
export type AttemptItem = components['schemas']['AttemptItemOut']

export const LETTERS = ['A', 'B', 'C', 'D'] as const

export const dateFmt = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

type StatusError = ApiError & { status?: number }

export function isNotFound(error: unknown) {
  return (error as StatusError | null)?.status === 404
}

// Same retry rule as LessonForm: never retry a 404, retry other failures once.
const retry = (count: number, err: unknown) => !isNotFound(err) && count < 1

export function usePack(packId: string) {
  return useQuery({
    queryKey: ['packs', 'detail', packId],
    retry,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/v1/packs/{pack_id}', {
        params: { path: { pack_id: packId } },
      })
      if (error || !data) throw { ...apiError(error), status: response.status } satisfies Partial<StatusError>
      return data
    },
  })
}

export function attemptKey(attemptId: string) {
  return ['attempts', 'detail', attemptId] as const
}

export function useAttempt(attemptId: string) {
  return useQuery({
    queryKey: attemptKey(attemptId),
    retry,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/v1/attempts/{attempt_id}', {
        params: { path: { attempt_id: attemptId } },
      })
      if (error || !data) throw { ...apiError(error), status: response.status } satisfies Partial<StatusError>
      return data
    },
  })
}
