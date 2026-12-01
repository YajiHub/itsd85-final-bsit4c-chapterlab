import { Link, useLocation, useNavigate } from 'react-router-dom'
import { backTarget } from '../lib/history'

/**
 * "← Lessons": returns to the page the student came from (like the browser's back button, so
 * scroll and tab state come back too), or to `fallback` when the page was opened directly.
 */
export function BackLink({ fallback, skip, className = '' }: { fallback: { to: string; label: string }; skip?: RegExp; className?: string }) {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const target = backTarget(pathname, fallback, skip)
  return (
    <Link
      to={target.to}
      aria-label={`Back to ${target.label.toLowerCase()}`}
      onClick={(event) => {
        if (target.steps === null || event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return
        event.preventDefault()
        navigate(target.steps)
      }}
      className={`inline-flex min-h-9 items-center gap-1.5 rounded-sm text-sm font-semibold text-indigo-700 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${className}`}
    >
      <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M19 12H5M11 18l-6-6 6-6" />
      </svg>
      {target.label}
    </Link>
  )
}
