import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../auth'
import { homeFor } from '../lib/roles'
import { Button } from '../components/Button'
import { Field } from '../components/Field'
import { Spinner } from '../components/Spinner'
import { StudyIcon } from '../components/StudyIcon'
import { errorMessage } from '../lib/errors'
import { inputClass, linkClass } from '../lib/styles'

// On the local dev server only, a name without "@" signs in as <name>@example.com, so the
// seeded test accounts (student1, student2, admin) are quick to type. Production builds skip this.
const LOCAL_SHORTHAND = import.meta.env.DEV

function fullEmail(value: string) {
  const name = value.trim()
  return LOCAL_SHORTHAND && name && !name.includes('@') ? `${name}@example.com` : value
}

const MIN_PASSWORD = 8

export default function SignIn({ mode = 'signin' }: { mode?: 'signin' | 'signup' }) {
  const signup = mode === 'signup'
  const { user, isLoading, login, register } = useAuth()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [touched, setTouched] = useState(false)
  const mutation = useMutation({
    mutationFn: () => (signup ? register(email.trim(), password) : login(fullEmail(email), password)),
  })
  const tooShort = signup && password.length > 0 && password.length < MIN_PASSWORD
  const mismatch = signup && confirm.length > 0 && confirm !== password
  const ready = signup ? !!email && password.length >= MIN_PASSWORD && confirm === password : !!email && !!password

  if (isLoading) return <Spinner center label="Loading your session…" />
  if (user) {
    const from = (location.state as { from?: string } | null)?.from
    return <Navigate to={from && from !== '/signin' && from !== '/signup' ? from : homeFor(user.role)} replace />
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    setTouched(true)
    if (ready) mutation.mutate()
  }

  return (
    <div className="mx-auto grid max-w-[78rem] items-stretch gap-4 lg:min-h-[min(42rem,calc(100vh-8rem))] lg:grid-cols-[1.12fr_1fr]">
      <section className="relative isolate order-2 flex min-h-[18rem] flex-col justify-between overflow-hidden rounded-2xl bg-hero p-7 text-white sm:p-10 lg:order-1 lg:p-12">
        <div aria-hidden="true" className="absolute -right-36 -top-12 -z-10 size-[34rem] rounded-full border border-paper/10" />
        <div aria-hidden="true" className="absolute -bottom-56 -right-36 -z-10 size-[36rem] rounded-full border border-paper/20 bg-indigo-600/40" />
        <div>
          <h2 className="display-title max-w-xl text-4xl leading-tight text-white sm:text-5xl lg:text-6xl">Study from your own notes.</h2>
          <p className="mt-5 max-w-[27rem] text-base leading-relaxed text-paper/85 sm:text-lg">Your course materials, chapter reviews and practice questions in one quiet space for focused study.</p>
        </div>
        <div className="mt-10 max-w-md space-y-3 border-t border-paper/15 pt-6">
          <p className="flex items-center gap-3 text-sm text-paper/85"><StudyIcon name="lesson" /> Study from your own material.</p>
          <p className="flex items-center gap-3 text-sm text-paper/85"><StudyIcon name="pack" /> Review concepts and revisit missed questions.</p>
        </div>
      </section>
      <section className="surface order-1 flex items-center px-6 py-9 sm:p-12 lg:order-2">
        <div className="mx-auto w-full max-w-sm">
          <h1 className="display-title text-4xl leading-tight">{signup ? 'Create your account' : 'Sign in'}</h1>
          <p className="mt-3 mb-8 text-slate-600">
            {signup ? 'Free for students. Your lessons stay private to your account.' : 'Access your personal study workspace.'}
          </p>
          {LOCAL_SHORTHAND && !signup && (
            <p className="-mt-4 mb-6 rounded-md bg-amber-50 p-3 text-sm text-amber-900">
              Local testing: sign in as student1, student2 or admin with the password "password".
            </p>
          )}
          <form onSubmit={submit} noValidate className="space-y-5">
        {mutation.isError && (
          <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
            {errorMessage(mutation.error, signup ? 'Sign up failed. Please try again.' : 'Sign in failed. Please try again.')}
          </p>
        )}
        <Field id="email" label="Email">
          {(aria) => (
            <input
              {...aria}
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={inputClass}
              placeholder="you@example.com"
            />
          )}
        </Field>
        <Field
          id="password"
          label="Password"
          hint={signup ? `At least ${MIN_PASSWORD} characters.` : undefined}
          error={(touched || tooShort) && signup && password.length < MIN_PASSWORD ? `Use at least ${MIN_PASSWORD} characters.` : undefined}
        >
          {(aria) => (
            <input
              {...aria}
              type="password"
              autoComplete={signup ? 'new-password' : 'current-password'}
              required
              minLength={signup ? MIN_PASSWORD : undefined}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={inputClass}
            />
          )}
        </Field>
        {signup && (
          <Field id="confirm" label="Confirm password" error={mismatch || (touched && confirm !== password) ? 'The passwords do not match.' : undefined}>
            {(aria) => (
              <input
                {...aria}
                type="password"
                autoComplete="new-password"
                required
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                className={inputClass}
              />
            )}
          </Field>
        )}
        <Button type="submit" className="mt-2 w-full" disabled={mutation.isPending || !email || !password}>
          {mutation.isPending ? (signup ? 'Creating account…' : 'Signing in…') : signup ? 'Create account' : 'Sign in'}
        </Button>
      </form>
          <p className="mt-6 text-center text-sm text-slate-600">
            {signup ? 'Already have an account? ' : 'New to ChapterLab? '}
            <Link to={signup ? '/signin' : '/signup'} className={linkClass}>
              {signup ? 'Sign in' : 'Create an account'}
            </Link>
          </p>
        </div>
      </section>
    </div>
  )
}
