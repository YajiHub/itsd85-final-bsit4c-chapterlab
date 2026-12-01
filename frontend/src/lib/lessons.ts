import { useMutation, useMutationState, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useMemo, useSyncExternalStore } from 'react'
import { api, apiError } from '../api/client'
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

/** After a delete: every list that may still show the lesson or pack, including the dashboard. */
export function refreshLibrary(client: QueryClient) {
  return Promise.all(
    [['lessons'], ['packs'], ['attempts'], ['dashboard'], ['review']].map((queryKey) => client.invalidateQueries({ queryKey })),
  )
}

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
      if (error || !data) throw { ...apiError(error), status: response.status }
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
      if (error || !data) throw { ...apiError(error), status: response.status }
      return data
    },
  })
}

/** `quiet` requests belong to a "generate all" run, which reports once at the end instead. */
export type GenerationOptions = Partial<Pick<components['schemas']['GenerateInput'], 'questionCount' | 'difficulty' | 'questionFormat' | 'questionFormats'>>
export type GenerateVars = { lessonId: string; lessonTitle: string; part: number; label: string; quiet?: boolean } & GenerationOptions

// Gateway statuses a proxy returns when it stops waiting; the API's own errors carry a JSON body.
const CUT_OFF = new Set([502, 503, 504, 524])
const POLL_MS = 4000
// Matches the server's RUNNING_WINDOW (6 minutes) plus a little slack.
const WAIT_MS = 7 * 60_000

// Labels name a place in one material, so they stay put when a new chapter shifts the indexes.
async function fetchPart(vars: GenerateVars) {
  const { data } = await api.GET('/api/v1/lessons/{lesson_id}/parts', {
    params: { path: { lesson_id: vars.lessonId } },
  })
  return data?.parts.find((p) => p.label === vars.label)
}

/** The part as it stands now; the page may have been showing an older order. */
async function currentPart(vars: GenerateVars) {
  let part
  try {
    part = await fetchPart(vars)
  } catch {
    return { index: vars.part, packId: null } // could not check; the page's index is the best guess
  }
  // Never generate a different part than the one the student picked.
  if (!part) throw new Error('This lesson changed. Reload the page and pick the part again.')
  return { index: part.index, packId: part.packId ?? null }
}

/** Poll the part until its generation settles; a new pack means it succeeded. */
async function waitForPack(vars: GenerateVars, before: string | null) {
  const until = Date.now() + WAIT_MS
  while (Date.now() < until) {
    await new Promise((resolve) => setTimeout(resolve, POLL_MS))
    let part
    try {
      part = await fetchPart(vars)
    } catch {
      continue
    }
    if (!part || part.generating) continue
    if (part.packId && part.packId !== before) return { packId: part.packId }
    break
  }
  throw new Error('Generation did not finish. Try again in a moment.')
}

/**
 * Generate a study pack for one part. The request keeps running if the student leaves the page;
 * a toast with a link to the new pack appears wherever they are when it finishes.
 */
export function useGenerate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationKey: ['generate'],
    mutationFn: async (vars: GenerateVars) => {
      const { index, packId: before } = await currentPart(vars)
      let result
      try {
        result = await api.POST('/api/v1/lessons/{lesson_id}/generate', {
          params: { path: { lesson_id: vars.lessonId } },
          body: {
            part: index,
            questionCount: vars.questionCount ?? 5,
            difficulty: vars.difficulty ?? 'mixed',
            questionFormat: vars.questionFormat ?? 'multiple_choice',
            questionFormats: vars.questionFormats,
          },
        })
      } catch {
        // The connection dropped; the server may still be generating.
        return waitForPack(vars, before)
      }
      const { data, error, response } = result
      if (data) return data
      // A proxy gave up waiting (Cloudflare stops at 100 s) while the server kept working.
      if (!apiError(error) && CUT_OFF.has(response.status)) return waitForPack(vars, before)
      throw error ?? new Error('Could not generate a study pack.')
    },
    onSuccess: ({ packId }, vars) => {
      if (vars.quiet) return
      toast({
        tone: 'success',
        title: 'Study pack ready',
        body: `${vars.lessonTitle}: ${vars.label}`,
        action: { label: 'Open study pack', to: `/packs/${packId}` },
      })
    },
    onError: (error, vars) => {
      if (vars.quiet) return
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

// ---------- generate all parts ----------

export type Batch = {
  lessonId: string
  total: number
  done: number
  current?: number
  status: 'running' | 'stopping' | 'paused' | 'finished' | 'failed'
  message?: string
}

let batches = new Map<string, Batch>()
const batchListeners = new Set<() => void>()

function setBatch(batch: Batch) {
  batches = new Map(batches).set(batch.lessonId, batch)
  batchListeners.forEach((listener) => listener())
}

export function useBatch(lessonId: string): Batch | undefined {
  return useSyncExternalStore(
    (listener) => {
      batchListeners.add(listener)
      return () => batchListeners.delete(listener)
    },
    () => batches.get(lessonId),
  )
}

export function stopBatch(lessonId: string) {
  const batch = batches.get(lessonId)
  if (batch?.status === 'running') setBatch({ ...batch, status: 'stopping' })
}

export function dismissBatch(lessonId: string) {
  batches = new Map(batches)
  batches.delete(lessonId)
  batchListeners.forEach((listener) => listener())
}

function isRateLimited(error: unknown) {
  const code = apiError(error)?.code
  return code === 'rate_limited' || code === 'quota_exhausted'
}

/**
 * Generate every part without a pack, one at a time. Keeps going if the student leaves the
 * page, pauses when the hourly limit is reached, and reports once at the end.
 */
export async function generateAll(
  run: (vars: GenerateVars) => Promise<unknown>,
  lesson: { id: string; title: string },
  parts: StudyPart[],
  options: GenerationOptions = {},
) {
  const todo = parts.filter((p) => !p.packId && !p.generating)
  if (!todo.length || batches.get(lesson.id)?.status === 'running') return
  let batch: Batch = { lessonId: lesson.id, total: todo.length, done: 0, status: 'running' }
  setBatch(batch)
  for (const part of todo) {
    if (batches.get(lesson.id)?.status !== 'running') break
    batch = { ...batch, current: part.index }
    setBatch(batch)
    try {
      await run({ lessonId: lesson.id, lessonTitle: lesson.title, part: part.index, label: part.label, quiet: true, ...options })
      batch = { ...batch, done: batch.done + 1 }
      setBatch({ ...batch, status: batches.get(lesson.id)?.status ?? 'running' })
    } catch (error) {
      const paused = isRateLimited(error)
      const message = paused
        ? `${errorMessage(error)} ${batch.done} of ${batch.total} parts were generated. Resume later to finish.`
        : `Stopped at ${part.label}. ${errorMessage(error, 'Try again in a moment.')}`
      setBatch({ ...batch, current: undefined, status: paused ? 'paused' : 'failed', message })
      toast({ tone: paused ? 'info' : 'error', title: paused ? 'Generation paused' : 'Generation stopped', body: `${lesson.title}. ${message}` })
      return
    }
  }
  const stopped = batches.get(lesson.id)?.status === 'stopping'
  setBatch({ ...batch, current: undefined, status: 'finished', message: stopped ? `Stopped after ${batch.done} of ${batch.total} parts.` : undefined })
  toast({
    tone: 'success',
    title: stopped ? 'Generation stopped' : 'All study parts ready',
    body: `${lesson.title}: ${plural(batch.done, 'study pack')} generated.`,
    action: { label: 'Open lesson', to: `/lessons/${lesson.id}` },
  })
}

function plural(n: number, word: string) {
  return `${n.toLocaleString()} ${word}${n === 1 ? '' : 's'}`
}
