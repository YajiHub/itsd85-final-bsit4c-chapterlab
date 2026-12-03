import { useSyncExternalStore } from 'react'

export const STORAGE_KEY = 'chapterlab_study_progress_v1'

export type PartProgress = {
  opened?: boolean
  listened?: boolean
  done?: boolean
  updatedAt?: number
}

export type StudyProgressMap = Record<string, PartProgress>

const EMPTY: StudyProgressMap = {}
const listeners = new Set<() => void>()

let cachedRaw: string | null | undefined = undefined
let cachedSnapshot: StudyProgressMap = EMPTY

function readRaw(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

function parseRaw(raw: string | null): StudyProgressMap {
  if (!raw) return EMPTY
  try {
    const parsed: unknown = JSON.parse(raw)
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
      return parsed as StudyProgressMap
    }
  } catch {
    // Ignore malformed storage entries.
  }
  return EMPTY
}

function getSnapshot(): StudyProgressMap {
  const raw = readRaw()
  if (raw === cachedRaw) return cachedSnapshot
  cachedRaw = raw
  cachedSnapshot = parseRaw(raw)
  return cachedSnapshot
}

function getServerSnapshot(): StudyProgressMap {
  return EMPTY
}

function emit() {
  for (const listener of listeners) listener()
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  const onStorage = (event: StorageEvent) => {
    if (event.key === STORAGE_KEY || event.key === null) {
      cachedRaw = undefined
      emit()
    }
  }
  window.addEventListener('storage', onStorage)
  return () => {
    listeners.delete(listener)
    window.removeEventListener('storage', onStorage)
  }
}

function updateEntry(key: string, updater: (prev: PartProgress | undefined) => PartProgress | null): void {
  const current = getSnapshot()
  const prev = current[key]
  const nextEntry = updater(prev)
  if (!nextEntry) return
  const next: StudyProgressMap = { ...current, [key]: nextEntry }
  try {
    const raw = JSON.stringify(next)
    window.localStorage.setItem(STORAGE_KEY, raw)
    cachedRaw = raw
    cachedSnapshot = next
  } catch {
    cachedRaw = undefined
    cachedSnapshot = next
  }
  emit()
}

export function partProgressKey(lessonId: string, partIndex: number, packId?: string | null): string {
  void packId
  return `lesson:${lessonId}:part:${partIndex}`
}

export function markPartOpened(key: string): void {
  updateEntry(key, (prev) => {
    if (prev?.opened) return null
    return { ...prev, opened: true, updatedAt: Date.now() }
  })
}

export function markPartListened(key: string): void {
  updateEntry(key, (prev) => ({
    ...prev,
    listened: true,
    done: true,
    updatedAt: Date.now(),
  }))
}

export function togglePartDone(key: string): void {
  updateEntry(key, (prev) => ({
    ...prev,
    done: !prev?.done,
    updatedAt: Date.now(),
  }))
}

export function useStudyProgress(): StudyProgressMap {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot)
}
