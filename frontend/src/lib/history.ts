import { useEffect } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'

/**
 * In-app back links. React Router keeps the position in the browser history as `history.state.idx`,
 * so we remember the page at each position and a back link can return to the page the student
 * actually came from (and say so), instead of a fixed parent list.
 */
const visited = new Map<number, string>()

function currentIndex(): number | null {
  const idx = (window.history.state as { idx?: unknown } | null)?.idx
  return typeof idx === 'number' ? idx : null
}

/** Call once in the layout. */
export function useTrackHistory() {
  const location = useLocation()
  const type = useNavigationType()
  useEffect(() => {
    const idx = currentIndex()
    if (idx === null) return
    if (type === 'PUSH') for (const key of [...visited.keys()]) if (key > idx) visited.delete(key)
    visited.set(idx, location.pathname + location.search)
  }, [location.key, location.pathname, location.search, type])
}

const PLACES: [RegExp, string][] = [
  [/^\/$/, 'Dashboard'],
  [/^\/lessons$/, 'Lessons'],
  [/^\/lessons\/[^/]+$/, 'Lesson'],
  [/^\/packs$/, 'Study packs'],
  [/^\/packs\/[^/]+$/, 'Study pack'],
  [/^\/practice$/, 'Practice'],
  [/^\/practice\/[^/]+$/, 'Practice'],
  [/^\/attempts\/[^/]+$/, 'Results'],
  [/^\/search$/, 'Search'],
  [/^\/admin$/, 'Admin'],
]

/** Forms (new, edit) are steps, not places to go back to. */
function placeName(pathname: string): string | null {
  if (/\/(new|edit)$/.test(pathname)) return null
  return PLACES.find(([pattern]) => pattern.test(pathname))?.[1] ?? null
}

export type BackTarget = { label: string; steps: number | null; to: string }

/**
 * Where "back" leads from the current page: the nearest earlier page in this tab that is a
 * different place (tab switches on the same page, and paths matching `skip`, are passed over),
 * else `fallback`.
 */
export function backTarget(pathname: string, fallback: { to: string; label: string }, skip?: RegExp): BackTarget {
  const idx = currentIndex()
  if (idx !== null) {
    for (let j = idx - 1; j >= 0; j--) {
      const entry = visited.get(j)
      if (entry === undefined) break
      const path = entry.split('?')[0]
      if (path === pathname || skip?.test(path)) continue
      const label = placeName(path)
      if (label) return { label, steps: j - idx, to: entry }
    }
  }
  return { ...fallback, steps: null }
}
