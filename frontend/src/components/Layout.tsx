import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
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
import { TeacherAudioPlayer } from './TeacherAudioPlayer'
import { Toaster } from './Toaster'

type NavIcon = 'dashboard' | 'lesson' | 'pack' | 'practice' | 'search' | 'break'

const NAV: Record<Role, { to: string; label: string; icon: NavIcon }[]> = {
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

const MOBILE_BOTTOM_NAV: Record<Role, { to: string; label: string; icon: NavIcon }[]> = {
  student: [
    { to: '/', label: 'Dashboard', icon: 'dashboard' },
    { to: '/lessons', label: 'Lessons', icon: 'lesson' },
    { to: '/practice', label: 'Practice', icon: 'practice' },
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

function ProfileIcon() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className="shrink-0"
    >
      <circle cx="12" cy="8" r="4" />
      <path d="M4 20c0-3.8 3.6-6 8-6s8 2.2 8 6" />
    </svg>
  )
}

export function Layout() {
  const { user, logout } = useAuth()
  const { motionBg, musicEnabled, toggleMusic } = useAtmosphere()
  const navigate = useNavigate()
  const location = useLocation()
  const [signingOut, setSigningOut] = useState(false)
  const [menuPath, setMenuPath] = useState<string | null>(null)
  const menuOpen = menuPath === location.pathname
  const pending = usePendingGenerations()
  useTrackHistory()

  const closeMenu = () => setMenuPath(null)
  const toggleMenu = () => setMenuPath((prev) => (prev === location.pathname ? null : location.pathname))

  useEffect(() => {
    if (!menuOpen) return
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') setMenuPath(null)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => {
      document.body.style.overflow = prevOverflow
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [menuOpen])

  async function signOut() {
    setSigningOut(true)
    closeMenu()
    try {
      await logout()
    } finally {
      setSigningOut(false)
      navigate('/signin', { replace: true })
    }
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
        <>
          <aside className="study-sidebar">
            <div className="flex items-center justify-between gap-2 px-0.5 md:mb-6 md:px-2">
              <Brand to={homePath} />
              <div className="flex shrink-0 items-center gap-1.5 md:hidden">
                <button
                  type="button"
                  aria-label={musicEnabled ? 'Turn off lo-fi music' : 'Turn on lo-fi music'}
                  aria-pressed={musicEnabled}
                  onClick={toggleMusic}
                  className={`inline-flex min-h-11 min-w-11 items-center justify-center rounded-lg border text-base font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                    musicEnabled
                      ? 'border-brand bg-brand text-on-brand'
                      : 'border-line bg-surface text-ink hover:bg-slate-100'
                  }`}
                >
                  <span aria-hidden="true">{musicEnabled ? '♫' : '♪'}</span>
                </button>
                <ThemeToggle className="size-11" />
                <button
                  type="button"
                  aria-label="Open menu"
                  aria-expanded={menuOpen}
                  onClick={toggleMenu}
                  className={`inline-flex min-h-11 items-center gap-1.5 rounded-lg border px-3 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                    menuOpen
                      ? 'border-brand bg-indigo-50 text-brand'
                      : 'border-line bg-surface text-ink hover:bg-slate-100'
                  }`}
                >
                  <span aria-hidden="true" className="text-base leading-none">☰</span>
                  <span>Menu</span>
                </button>
              </div>
            </div>

            <nav aria-label="Main" className="hidden md:flex md:flex-col md:gap-1">
              {NAV[user.role].map((item) => (
                <NavLink key={item.to} to={item.to} end={item.to === '/'} className="study-nav-link relative">
                  <StudyIcon name={item.icon} className="shrink-0" />
                  <span className="truncate text-left">{item.label}</span>
                  {item.to === '/practice' && (
                    <span className="ml-auto">
                      <DueBadge />
                    </span>
                  )}
                </NavLink>
              ))}
            </nav>

            {user.role === 'student' && (
              <div className="mt-7 hidden px-2 md:block">
                <NavLink
                  to="/lessons/new"
                  className="flex min-h-12 items-center justify-center gap-2 rounded-full border-[1.5px] border-brand bg-surface px-4 py-2 text-[0.95rem] font-semibold text-brand transition-colors hover:bg-indigo-50 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                >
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
              <Link
                to={user.role === 'admin' ? '/admin/profile' : '/profile'}
                className="flex items-center gap-2.5 rounded-xl px-2 py-1.5 transition-colors hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                <span
                  className="grid size-9 shrink-0 place-items-center rounded-full bg-indigo-100 text-sm font-bold uppercase text-indigo-700"
                  aria-hidden="true"
                >
                  {user.email.charAt(0)}
                </span>
                <div className="min-w-0">
                  <p className="truncate text-xs font-semibold text-ink" title={user.email}>{user.email}</p>
                  <p className="text-xs text-slate-500">Profile &amp; settings</p>
                </div>
              </Link>
              <div className="flex gap-2">
                <ThemeToggle />
                <Button variant="secondary" className="flex-1" onClick={signOut} disabled={signingOut}>
                  {signingOut ? 'Signing out…' : 'Sign out'}
                </Button>
              </div>
            </div>
          </aside>

          {/* Compact Floating Mobile Navigation Sheet */}
          {menuOpen && (
            <div
              className="fixed inset-0 z-50 flex items-end justify-end bg-slate-950/40 p-2 pb-[4.5rem] md:hidden"
              onClick={closeMenu}
            >
              <div
                role="dialog"
                aria-modal="true"
                aria-label="Navigation menu"
                className="flex max-h-[74dvh] w-[min(17.5rem,76vw)] flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl"
                onClick={(event) => event.stopPropagation()}
              >
                <div className="flex shrink-0 items-center justify-between gap-2 border-b border-line px-3 py-2.5">
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="study-brand-mark" aria-hidden="true">c.</span>
                    <h2 className="truncate text-sm font-bold text-ink">Menu</h2>
                  </div>
                  <button
                    type="button"
                    onClick={closeMenu}
                    aria-label="Close menu"
                    className="inline-flex min-h-8 items-center justify-center rounded-lg border border-line bg-surface-2 px-2.5 text-xs font-semibold text-ink hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                  >
                    Close
                  </button>
                </div>

                <div className="flex-1 space-y-2.5 overflow-y-auto px-3 py-2.5">
                  {user.role === 'student' && (
                    <NavLink
                      to="/lessons/new"
                      className="flex min-h-10 w-full items-center justify-center gap-1.5 rounded-xl bg-brand px-3 text-xs font-semibold text-on-brand transition-colors hover:bg-brand-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                    >
                      <StudyIcon name="plus" width={16} height={16} /> New lesson
                    </NavLink>
                  )}

                  <nav
                    aria-label="Mobile menu"
                    className={user.role === 'student' ? 'grid grid-cols-2 gap-1.5' : 'space-y-1'}
                  >
                    {NAV[user.role].map((item) => (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        end={item.to === '/'}
                        className={({ isActive }) =>
                          `relative flex min-h-10 items-center gap-1.5 rounded-xl border px-2.5 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                            isActive
                              ? 'border-brand/40 bg-indigo-50 font-bold text-indigo-700'
                              : 'border-line bg-surface-2/60 text-slate-700 hover:bg-slate-100 hover:text-ink'
                          }`
                        }
                      >
                        <StudyIcon name={item.icon} width={15} height={15} className="shrink-0" />
                        <span className="truncate">{item.label}</span>
                        {item.to === '/practice' && (
                          <span className="ml-auto">
                            <DueBadge />
                          </span>
                        )}
                      </NavLink>
                    ))}
                    <NavLink
                      to={user.role === 'admin' ? '/admin/profile' : '/profile'}
                      className={({ isActive }) =>
                        `flex min-h-10 items-center gap-1.5 rounded-xl border px-2.5 text-xs font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                          isActive
                            ? 'border-brand/40 bg-indigo-50 font-bold text-indigo-700'
                            : 'border-line bg-surface-2/60 text-slate-700 hover:bg-slate-100 hover:text-ink'
                        }`
                      }
                    >
                      <ProfileIcon />
                      <span className="truncate">Profile</span>
                    </NavLink>
                  </nav>

                  <div className="border-t border-line pt-2.5">
                    <AtmosphereControls />
                  </div>
                </div>

                <div className="shrink-0 space-y-2 border-t border-line bg-surface-2/60 px-3 py-2.5">
                  <div className="flex items-center gap-2">
                    <span
                      className="grid size-7 shrink-0 place-items-center rounded-full bg-indigo-100 text-xs font-bold uppercase text-indigo-700"
                      aria-hidden="true"
                    >
                      {user.email.charAt(0)}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-semibold text-ink" title={user.email}>{user.email}</p>
                      <p className="text-[11px] capitalize text-slate-500">{user.role}</p>
                    </div>
                  </div>
                  <Button variant="secondary" className="!min-h-9 w-full text-xs" onClick={signOut} disabled={signingOut}>
                    {signingOut ? 'Signing out…' : 'Sign out'}
                  </Button>
                </div>
              </div>
            </div>
          )}

          {/* Sleek Fixed Mobile Bottom Nav Bar */}
          <nav
            aria-label="Main"
            className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface-2/95 backdrop-blur md:hidden"
          >
            <div className={`grid gap-1 px-1.5 py-1.5 ${user.role === 'student' ? 'grid-cols-5' : 'grid-cols-2'}`}>
              {MOBILE_BOTTOM_NAV[user.role].map((item) => (
                <NavLink key={item.to} to={item.to} end={item.to === '/'} className="study-nav-link relative">
                  <StudyIcon name={item.icon} className="shrink-0" />
                  <span className="truncate text-center">{item.label}</span>
                  {item.to === '/practice' && (
                    <span className="absolute right-1.5 top-1">
                      <DueBadge />
                    </span>
                  )}
                </NavLink>
              ))}
              <button
                type="button"
                aria-expanded={menuOpen}
                onClick={toggleMenu}
                className={`study-nav-link relative ${menuOpen ? 'bg-indigo-50 font-bold text-indigo-700' : ''}`}
              >
                <span aria-hidden="true" className="text-[18px] leading-none">☰</span>
                <span className="truncate text-center">Menu</span>
              </button>
            </div>
          </nav>
        </>
      ) : (
        <header className="relative z-10 mx-auto flex max-w-[90rem] items-center justify-between px-5 py-5 sm:px-9">
          <Brand to={homePath} />
          <ThemeToggle />
        </header>
      )}
      <main id="main" tabIndex={-1} className={`${user ? 'study-main' : 'mx-auto max-w-[90rem] px-5 pb-10 sm:px-9'} focus:outline-none`}>
        <Outlet />
      </main>
      <TeacherAudioPlayer />
      <Toaster />
    </div>
  )
}
