import { useSyncExternalStore } from 'react'

export type Toast = {
  id: number
  tone: 'success' | 'error' | 'info'
  title: string
  body?: string
  action?: { label: string; to: string }
}

let toasts: Toast[] = []
let nextId = 1
const listeners = new Set<() => void>()

function emit() {
  listeners.forEach((listener) => listener())
}

export function dismissToast(id: number) {
  toasts = toasts.filter((toast) => toast.id !== id)
  emit()
}

/** Show a message that survives page changes. Errors stay until dismissed; others fade after 8s. */
export function toast(input: Omit<Toast, 'id'>) {
  const id = nextId++
  toasts = [...toasts.slice(-3), { ...input, id }]
  emit()
  if (input.tone !== 'error') window.setTimeout(() => dismissToast(id), 8000)
  return id
}

export function useToasts() {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    () => toasts,
    () => toasts,
  )
}
