import { Link } from 'react-router-dom'
import { dismissToast, useToasts } from '../lib/toast'

const TONES = {
  success: 'border-teal-200 bg-surface',
  error: 'border-red-200 bg-surface',
  info: 'border-line bg-surface',
}

const DOTS = { success: 'bg-teal-600', error: 'bg-red-500', info: 'bg-brand' }

/** Bottom-right stack of messages. Polite live region so screen readers hear each one once. */
export function Toaster() {
  const toasts = useToasts()
  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex flex-col items-end gap-2 sm:left-auto sm:w-96"
    >
      {toasts.map((item) => (
        <div
          key={item.id}
          role={item.tone === 'error' ? 'alert' : 'status'}
          className={`toast-enter pointer-events-auto flex w-full gap-3 rounded-xl border p-4 shadow-lg ${TONES[item.tone]}`}
        >
          <span className={`mt-1.5 size-2.5 shrink-0 rounded-full ${DOTS[item.tone]}`} aria-hidden="true" />
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-ink">{item.title}</p>
            {item.body && <p className="mt-1 text-sm leading-relaxed text-slate-600">{item.body}</p>}
            {item.action && (
              <Link
                to={item.action.to}
                onClick={() => dismissToast(item.id)}
                className="mt-2 inline-flex text-sm font-semibold text-indigo-700 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                {item.action.label} →
              </Link>
            )}
          </div>
          <button
            type="button"
            onClick={() => dismissToast(item.id)}
            className="-m-1 grid size-8 shrink-0 place-items-center rounded-md text-slate-500 hover:bg-slate-100 hover:text-ink focus-visible:outline-2 focus-visible:outline-brand"
            aria-label="Dismiss message"
          >
            <svg viewBox="0 0 16 16" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
              <path d="m4 4 8 8m0-8-8 8" />
            </svg>
          </button>
        </div>
      ))}
    </div>
  )
}
