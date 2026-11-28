import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth, type Role } from '../auth'
import { Button } from './Button'
import { StudyIcon } from './StudyIcon'

const NAV: Record<Role, { to: string; label: string; icon: 'dashboard' | 'lesson' | 'pack' }[]> = {
  student: [
    { to: '/', label: 'Dashboard', icon: 'dashboard' },
    { to: '/lessons', label: 'Lessons', icon: 'lesson' },
    { to: '/packs', label: 'Study packs', icon: 'pack' },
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

export function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [signingOut, setSigningOut] = useState(false)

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
    <div className={`study-shell ${user ? 'signed-in' : ''}`}>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:shadow"
      >
        Skip to content
      </a>
      {user ? (
        <aside className="study-sidebar">
          <div className="flex items-center justify-between gap-3 px-1 md:mb-11 md:px-2">
            <Brand />
            <Button variant="secondary" className="!px-3 md:hidden" onClick={signOut} disabled={signingOut}>
              {signingOut ? 'Signing out…' : 'Sign out'}
            </Button>
          </div>
          <nav aria-label="Main" className="-mx-1 mt-3 flex gap-1 overflow-x-auto px-1 md:mx-0 md:mt-0 md:flex-col md:overflow-visible md:px-0">
            {NAV[user.role].map((item) => (
              <NavLink key={item.to} to={item.to} end={item.to === '/'} className="study-nav-link">
                <StudyIcon name={item.icon} />
                {item.label}
              </NavLink>
            ))}
          </nav>
          {user.role === 'student' && (
            <div className="mt-7 hidden px-2 md:block">
              <NavLink to="/lessons/new" className="flex min-h-11 items-center justify-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600">
                <StudyIcon name="plus" width={18} height={18} /> New lesson
              </NavLink>
            </div>
          )}
          <div className="mt-auto hidden border-t border-slate-200 pt-4 md:block">
            <div className="flex items-center gap-2.5 px-2 pb-4">
              <span className="grid size-9 shrink-0 place-items-center rounded-full bg-indigo-100 text-sm font-bold uppercase text-indigo-700" aria-hidden="true">{user.email.charAt(0)}</span>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold" title={user.email}>{user.email}</p>
                <p className="text-xs capitalize text-slate-500">{user.role}</p>
              </div>
            </div>
            <Button variant="secondary" className="w-full" onClick={signOut} disabled={signingOut}>
              {signingOut ? 'Signing out…' : 'Sign out'}
            </Button>
          </div>
        </aside>
      ) : (
        <header className="mx-auto flex max-w-[90rem] items-center justify-between px-5 py-5 sm:px-9">
          <Brand />
        </header>
      )}
      <main id="main" tabIndex={-1} className={`${user ? 'study-main' : 'mx-auto max-w-[90rem] px-5 pb-10 sm:px-9'} focus:outline-none`}>
        <Outlet />
      </main>
    </div>
  )
}
