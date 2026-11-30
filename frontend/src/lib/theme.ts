import { useSyncExternalStore } from 'react'

export type Theme = 'light' | 'dark'
const KEY = 'chapterlab-theme'
const listeners = new Set<() => void>()

function stored(): Theme | null {
  try {
    const value = localStorage.getItem(KEY)
    return value === 'light' || value === 'dark' ? value : null
  } catch {
    return null
  }
}

function systemTheme(): Theme {
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function currentTheme(): Theme {
  return document.documentElement.classList.contains('dark') ? 'dark' : 'light'
}

function apply(theme: Theme) {
  document.documentElement.classList.toggle('dark', theme === 'dark')
  listeners.forEach((listener) => listener())
}

/** Follow the OS until the student picks a theme themselves. */
export function initTheme() {
  apply(stored() ?? systemTheme())
  window.matchMedia?.('(prefers-color-scheme: dark)').addEventListener('change', (event) => {
    if (!stored()) apply(event.matches ? 'dark' : 'light')
  })
}

function reducedMotion() {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

/**
 * Switch theme with an ink drop that spreads from `origin` (the toggle button).
 * Falls back to an instant switch without View Transitions or with reduced motion.
 */
export function setTheme(theme: Theme, origin?: { x: number; y: number }) {
  try {
    localStorage.setItem(KEY, theme)
  } catch {
    // Private mode: the choice lasts for this tab only.
  }
  const doc = document as Document & { startViewTransition?: (cb: () => void) => unknown }
  if (!doc.startViewTransition || reducedMotion() || !origin) {
    apply(theme)
    return
  }
  const root = document.documentElement
  const radius = Math.hypot(
    Math.max(origin.x, window.innerWidth - origin.x),
    Math.max(origin.y, window.innerHeight - origin.y),
  )
  root.style.setProperty('--drop-x', `${origin.x}px`)
  root.style.setProperty('--drop-y', `${origin.y}px`)
  root.style.setProperty('--drop-r', `${radius}px`)
  const ripple = document.createElement('span')
  ripple.className = 'ink-ripple'
  ripple.style.left = `${origin.x}px`
  ripple.style.top = `${origin.y}px`
  document.body.appendChild(ripple)
  window.setTimeout(() => ripple.remove(), 900)
  doc.startViewTransition(() => apply(theme))
}

export function useTheme(): Theme {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    currentTheme,
    () => 'light',
  )
}
