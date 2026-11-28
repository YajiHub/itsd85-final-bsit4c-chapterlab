import { useMutation, useMutationState, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo } from 'react'
import { api, type ApiError } from '../api/client'
import type { components } from '../api/schema'
import { errorMessage } from './errors'
import { isNotFound } from './study'
import { toast } from './toast'

export type Lesson = components['schemas']['LessonOut']
export type LessonSummary = components['schemas']['LessonSummary']
export type StudyPart = components['schemas']['StudyPart']
export type MaterialSummary = components['schemas']['MaterialSummary']

const retry = (count: number, err: unknown) => !isNotFound(err) && count < 1

export const lessonKey = (lessonId: string) => ['lessons', 'detail', lessonId] as const
export const partsKey = (lessonId: string) => ['lessons', 'parts', lessonId] as const

/** Pending generate requests from this tab, so the UI can show progress across pages. */
export function usePendingGenerations() {
  return useMutationState({
    filters: { mutationKey: ['generate'], status: 'pending' },
    select: (mutation) => mutation.state.variables as GenerateVars,
  })
}

/** Labels of every generate request this tab has made for a lesson (pending or finished). */
export function useStartedGenerations(lessonId: string) {
  const labels = useMutationState({
    filters: { mutationKey: ['generate'] },
    select: (mutation) => mutation.state.variables as GenerateVars,
  })
    .filter((v) => v.lessonId === lessonId)
    .map((v) => v.label)
    .join('\n')
  return useMemo(() => new Set(labels ? labels.split('\n') : []), [labels])
}

export function useLesson(lessonId: string) {
  const pending = usePendingGenerations().some((v) => v.lessonId === lessonId)
  return useQuery({
    queryKey: lessonKey(lessonId),
    retry,
    // Generation may be running from another tab or before a refresh; poll until it settles.
    refetchInterval: (query) => (pending || query.state.data?.generating ? 4000 : false),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/v1/lessons/{lesson_id}', {
        params: { path: { lesson_id: lessonId } },
      })
      if (error || !data) throw { ...(error as ApiError), status: response.status }
      return data
    },
  })
}

export function useParts(lessonId: string, enabled = true) {
  const pending = usePendingGenerations().some((v) => v.lessonId === lessonId)
  return useQuery({
    queryKey: partsKey(lessonId),
    enabled,
    retry,
    refetchInterval: (query) => (pending || query.state.data?.parts.some((p) => p.generating) ? 4000 : false),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/v1/lessons/{lesson_id}/parts', {
        params: { path: { lesson_id: lessonId } },
      })
      if (error || !data) throw { ...(error as ApiError), status: response.status }
      return data
    },
  })
}

export type GenerateVars = { lessonId: string; lessonTitle: string; part: number; label: string }

/**
 * Generate a study pack for one part. The request keeps running if the student leaves the page;
 * a toast with a link to the new pack appears wherever they are when it finishes.
 */
export function useGenerate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationKey: ['generate'],
    mutationFn: async (vars: GenerateVars) => {
      const { data, error } = await api.POST('/api/v1/lessons/{lesson_id}/generate', {
        params: { path: { lesson_id: vars.lessonId } },
        body: { part: vars.part },
      })
      if (error || !data) throw error ?? new Error('Could not generate a study pack.')
      return data
    },
    onSuccess: ({ packId }, vars) => {
      toast({
        tone: 'success',
        title: 'Study pack ready',
        body: `${vars.lessonTitle}: ${vars.label}`,
        action: { label: 'Open study pack', to: `/packs/${packId}` },
      })
    },
    onError: (error, vars) => {
      toast({
        tone: 'error',
        title: 'Generation did not finish',
        body: `${vars.label}. ${errorMessage(error, 'Try again in a moment.')} Your material is saved.`,
      })
    },
    onSettled: (_data, _error, vars) =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ['lessons'] }),
        queryClient.invalidateQueries({ queryKey: partsKey(vars.lessonId) }),
        queryClient.invalidateQueries({ queryKey: ['packs'] }),
      ]),
  })
}

export async function uploadMaterial(lessonId: string, body: components['schemas']['MaterialInput']) {
  const { data, error } = await api.POST('/api/v1/lessons/{lesson_id}/materials', {
    params: { path: { lesson_id: lessonId } },
    body,
  })
  if (error || !data) throw error ?? new Error('Could not save this material.')
  return data
}
