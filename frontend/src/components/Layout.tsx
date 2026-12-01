import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { setCsrfToken } from '../api/client'
import { useAuth, type Role } from '../auth'
import { useAtmosphere } from '../lib/atmosphere'
import { useTrackHistory } from '../lib/history'
import { usePendingGenerations } from '../lib/lessons'
import { useReviewSummary } from '../lib/practice'
import { toast } from '../lib/toast'
import { AmbientBackground } from './AmbientBackground'
import { AtmosphereControls } from './AtmosphereControls'
import { Button } from './Button'
import { DeleteAccountDialog } from './DeleteAccountDialog'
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

function Brand({ to }: { to: string }) {
  return (
    <Link
      to={to}
      aria-label="ChapterLab home"
      className="flex min-w-0 items-center gap-2 rounded-lg transition-opacity hover:opacity-85 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand sm:gap-2.5"
    >
      <span className="study-brand-mark" aria-hidden="true">c.</span>
      <span className="study-brand-name truncate">ChapterLab<span className="text-indigo-500">.</span></span>
    </Link>
  )
}

/** Number of review questions due now, next to "Practice". */
function DueBadge() {
  const due = useReviewSummary().data?.due ?? 0
  if (!due) return null
  return (
    <span className="rounded-full bg-brand px-1.5 py-0.5 text-[10px] font-semibold leading-none tabular-nums text-on-brand md:ml-auto md:px-2 md:text-xs">
      {due > 99 ? '99+' : due}
      <span className="sr-only"> review questions due</span>
    </span>
  )
}

export function Layout() {
  const { user, logout } = useAuth()
  const { motionBg } = useAtmosphere()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [signingOut, setSigningOut] = useState(false)
  const [mobileToolsOpen, setMobileToolsOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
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

  function handleAccountDeleted() {
    setDeleteOpen(false)
    setCsrfToken(null)
    queryClient.clear()
    queryClient.setQueryData(['auth', 'me'], null)
    toast({ tone: 'info', title: 'Account deleted' })
    navigate('/signin', { replace: true })
  }

  const homePath = user ? (user.role === 'admin' ? '/admin' : '/') : '/signin'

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
          <div className="flex items-center justify-between gap-2 px-0.5 md:mb-6 md:px-2">
            <Brand to={homePath} />
            <div className="flex shrink-0 items-center gap-1.5 md:hidden">
              <button
                type="button"
                aria-expanded={mobileToolsOpen}
                aria-label="Timer and music"
                onClick={() => setMobileToolsOpen((prev) => !prev)}
                className={`inline-flex min-h-9 items-center gap-1 rounded-lg border px-2.5 text-xs font-semibold transition-colors ${
                  mobileToolsOpen ? 'border-brand bg-indigo-50 text-brand' : 'border-line bg-surface text-ink'
                }`}
              >
                <span aria-hidden="true">♪</span>
                <span className="hidden xs:inline sm:inline">Timer</span>
              </button>
              <ThemeToggle />
              <Button variant="secondary" className="!min-h-9 !px-2.5 text-xs" onClick={signOut} disabled={signingOut}>
                {signingOut ? '…' : 'Sign out'}
              </Button>
            </div>
          </div>
          {mobileToolsOpen && (
            <div className="mt-3 space-y-2 md:hidden">
              <AtmosphereControls />
              {user.role === 'student' && (
                <div className="flex justify-end px-1">
                  <button
                    type="button"
                    onClick={() => {
                      setMobileToolsOpen(false)
                      setDeleteOpen(true)
                    }}
                    className="text-xs text-red-700 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                  >
                    Delete account
                  </button>
                </div>
              )}
            </div>
          )}
          <nav
            aria-label="Main"
            className={`mt-3 grid gap-1.5 md:mt-0 md:flex md:flex-col md:gap-1 ${
              user.role === 'student' ? 'grid-cols-4' : 'grid-cols-1'
            }`}
          >
            {NAV[user.role].map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === '/'} className="study-nav-link relative">
                <StudyIcon name={item.icon} className="shrink-0" />
                <span className="truncate text-center md:text-left">{item.label}</span>
                {item.to === '/practice' && (
                  <span className="absolute right-1.5 top-1.5 md:static md:ml-auto">
                    <DueBadge />
                  </span>
                )}
              </NavLink>
            ))}
            {user.role === 'student' && (
              <NavLink
                to="/lessons/new"
                className="study-nav-link border border-brand/40 bg-surface text-brand md:hidden"
              >
                <StudyIcon name="plus" className="shrink-0" />
                <span className="truncate text-center">New lesson</span>
              </NavLink>
            )}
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
            <AtmosphereControls />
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
            {user.role === 'student' && (
              <div className="px-2">
                <button
                  type="button"
                  onClick={() => setDeleteOpen(true)}
                  className="text-xs text-red-700 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                >
                  Delete account
                </button>
              </div>
            )}
          </div>
        </aside>
      ) : (
        <header className="relative z-10 mx-auto flex max-w-[90rem] items-center justify-between px-5 py-5 sm:px-9">
          <Brand to={homePath} />
          <ThemeToggle />
        </header>
      )}
      <main id="main" tabIndex={-1} className={`${user ? 'study-main' : 'mx-auto max-w-[90rem] px-5 pb-10 sm:px-9'} focus:outline-none`}>
        <Outlet />
      </main>
      {user?.role === 'student' && (
        <DeleteAccountDialog
          open={deleteOpen}
          onClose={() => setDeleteOpen(false)}
          onDeleted={handleAccountDeleted}
        />
      )}
      <Toaster />
    </div>
  )
}
