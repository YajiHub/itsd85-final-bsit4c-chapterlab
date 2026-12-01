import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth, type Role } from '../auth'
import { useAtmosphere } from '../lib/atmosphere'
import { useTrackHistory } from '../lib/history'
import { usePendingGenerations } from '../lib/lessons'
import { useReviewSummary } from '../lib/practice'
import { AmbientBackground } from './AmbientBackground'
import { AtmosphereControls } from './AtmosphereControls'
import { Button } from './Button'
import { StudyIcon } from './StudyIcon'
import { ThemeToggle } from './ThemeToggle'
import { Toaster } from './Toaster'

const NAV: Record<Role, { to: string; label: string; icon: 'dashboard' | 'lesson' | 'pack' | 'practice' | 'search' | 'break' }[]> = {
  student: [
    { to: '/', label: 'Dashboard', icon: 'dashboard' },
    { to: '/lessons', label: 'Lessons', icon: 'lesson' },
    { to: '/packs', label: 'Study packs', icon: 'pack' },
    { to: '/practice', label: 'Practice', icon: 'practice' },
    { to: '/learning', label: 'Learning hub', icon: 'dashboard' },
    { to: '/break', label: 'Study break', icon: 'break' },
    { to: '/search', label: 'Search', icon: 'search' },
  ],
  admin: [{ to: '/admin', label: 'Administration', icon: 'dashboard' }],
}

function Brand() {
  return (
    <div className="flex min-w-0 items-center gap-2.5">
      <span className="study-brand-mark" aria-hidden="true">c.</span>
      <span className="study-brand-name">ChapterLab<span className="text-indigo-500">.</span></span>
    </div>
  )
}

/** Number of review questions due now, next to "Practice". */
function DueBadge() {
  const due = useReviewSummary().data?.due ?? 0
  if (!due) return null
  return (
    <span className="ml-auto rounded-full bg-brand px-2 py-0.5 text-xs font-semibold tabular-nums text-on-brand">
      {due > 99 ? '99+' : due}
      <span className="sr-only"> review questions due</span>
    </span>
  )
}

export function Layout() {
  const { user, logout } = useAuth()
  const { motionBg } = useAtmosphere()
  const navigate = useNavigate()
  const [signingOut, setSigningOut] = useState(false)
  const [mobileToolsOpen, setMobileToolsOpen] = useState(false)
  const pending = usePendingGenerations()
  useTrackHistory()

  async function signOut() {
    setSigningOut(true)
    try {
      await logout()
    } finally {
      setSigningOut(false)
      navigate('/signin', { replace: true })
    }
  }

  return (
    <div className={`study-shell relative ${user ? 'signed-in' : ''}`}>
      <AmbientBackground enabled={motionBg} />
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:shadow"
      >
        Skip to content
      </a>
      {user ? (
        <aside className="study-sidebar">
          <div className="flex items-center justify-between gap-3 px-1 md:mb-11 md:px-2">
            <Brand />
            <div className="flex items-center gap-2 md:hidden">
              {user.role === 'student' && (
                <button
                  type="button"
                  aria-expanded={mobileToolsOpen}
                  aria-label="Timer and music"
                  onClick={() => setMobileToolsOpen((prev) => !prev)}
                  className={`inline-flex min-h-10 items-center gap-1 rounded-lg border px-2.5 text-xs font-semibold ${
                    mobileToolsOpen ? 'border-brand bg-indigo-50 text-brand' : 'border-line bg-surface text-ink'
                  }`}
                >
                  <span aria-hidden="true">♪</span>
                  <span>Timer</span>
                </button>
              )}
              <ThemeToggle />
              <Button variant="secondary" className="!px-3" onClick={signOut} disabled={signingOut}>
                {signingOut ? 'Signing out…' : 'Sign out'}
              </Button>
            </div>
          </div>
          {user.role === 'student' && mobileToolsOpen && (
            <div className="mt-3 md:hidden">
              <AtmosphereControls />
            </div>
          )}
          <nav aria-label="Main" className="-mx-1 mt-3 flex gap-1 overflow-x-auto px-1 md:mx-0 md:mt-0 md:flex-col md:overflow-visible md:px-0">
            {NAV[user.role].map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === '/'} className="study-nav-link">
                <StudyIcon name={item.icon} />
                {item.label}
                {item.to === '/practice' && <DueBadge />}
              </NavLink>
            ))}
          </nav>
          {user.role === 'student' && (
            <div className="mt-7 hidden px-2 md:block">
              <NavLink to="/lessons/new" className="flex min-h-12 items-center justify-center gap-2 rounded-full border-[1.5px] border-brand bg-surface px-4 py-2 text-[0.95rem] font-semibold text-brand transition-colors hover:bg-indigo-50 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand">
                <StudyIcon name="plus" width={18} height={18} /> New lesson
              </NavLink>
            </div>
          )}
          {pending.length > 0 && (
            <Link
              to={`/lessons/${pending[0].lessonId}`}
              className="mt-5 hidden items-center gap-2.5 rounded-lg border border-line bg-surface px-3 py-2.5 text-xs text-slate-700 hover:border-brand md:flex"
              aria-live="polite"
            >
              <span className="size-3.5 shrink-0 animate-spin rounded-full border-2 border-slate-300 border-t-brand" aria-hidden="true" />
              <span className="min-w-0">
                <span className="block font-semibold text-ink">Generating {pending.length > 1 ? `${pending.length} study packs` : 'a study pack'}</span>
                <span className="block truncate">{pending[0].lessonTitle}</span>
              </span>
            </Link>
          )}
          <div className="mt-auto hidden space-y-4 border-t border-slate-200 pt-4 md:block">
            {user.role === 'student' && <AtmosphereControls />}
            <div className="flex items-center gap-2.5 px-2">
              <span className="grid size-9 shrink-0 place-items-center rounded-full bg-indigo-100 text-sm font-bold uppercase text-indigo-700" aria-hidden="true">{user.email.charAt(0)}</span>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold" title={user.email}>{user.email}</p>
                <p className="text-xs capitalize text-slate-500">{user.role}</p>
              </div>
            </div>
            <div className="flex gap-2">
              <ThemeToggle />
              <Button variant="secondary" className="flex-1" onClick={signOut} disabled={signingOut}>
                {signingOut ? 'Signing out…' : 'Sign out'}
              </Button>
            </div>
          </div>
        </aside>
      ) : (
        <header className="mx-auto flex max-w-[90rem] items-center justify-between px-5 py-5 sm:px-9">
          <Brand />
          <ThemeToggle />
        </header>
      )}
      <main id="main" tabIndex={-1} className={`${user ? 'study-main' : 'mx-auto max-w-[90rem] px-5 pb-10 sm:px-9'} focus:outline-none`}>
        <Outlet />
      </main>
      <Toaster />
    </div>
  )
}
