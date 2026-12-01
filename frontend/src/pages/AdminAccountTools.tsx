import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'

const MIN = 8

/** Lets an administrator open an account for someone who cannot use the sign up page. */
export function NewAccountForm() {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<'student' | 'admin'>('student')
  const [done, setDone] = useState('')
  const create = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/admin/accounts', { body: { email, password, role } })
      if (error || !data) throw error || new Error('Could not create the account.')
      return data
    },
    onSuccess: (account) => {
      setDone(`Created ${account.email}. Share the password with them privately.`)
      setEmail('')
      setPassword('')
      setRole('student')
      queryClient.invalidateQueries({ queryKey: ['administration'] })
    },
  })
  if (!open) {
    return (
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <Button onClick={() => { setOpen(true); setDone('') }}>New account</Button>
        {done && <p role="status" className="text-sm text-teal-900">{done}</p>}
      </div>
    )
  }
  const short = password.length > 0 && password.length < MIN
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (password.length < MIN) return
    create.mutate(undefined, { onSuccess: () => setOpen(false) })
  }
  return (
    <form onSubmit={submit} aria-label="New account" className="mb-5 grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:grid-cols-[1fr_1fr_auto_auto] sm:items-end sm:p-5">
      <label className="grid gap-1 text-sm font-medium">
        Email
        <input className={inputClass} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="off" />
      </label>
      <label className="grid gap-1 text-sm font-medium">
        Temporary password
        <input className={inputClass} type="password" required minLength={MIN} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" aria-invalid={short} />
      </label>
      <label className="grid gap-1 text-sm font-medium">
        Role
        <select className={inputClass} value={role} onChange={(e) => setRole(e.target.value as 'student' | 'admin')}>
          <option value="student">Student</option>
          <option value="admin">Administrator</option>
        </select>
      </label>
      <div className="flex gap-2">
        <Button type="submit" disabled={create.isPending}>Create</Button>
        <Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
      </div>
      {short && <p className="text-sm text-red-800 sm:col-span-4">Use at least 8 characters.</p>}
      {create.isError && (
        <p role="alert" className="text-sm text-red-800 sm:col-span-4">
          {errorMessage(create.error, 'Could not create the account.')}
        </p>
      )}
    </form>
  )
}

/** Sets a new password for another account; the server signs that account out everywhere. */
export function ResetPassword({ id, email }: { id: string; email: string }) {
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [done, setDone] = useState(false)
  const reset = useMutation({
    mutationFn: async () => {
      const { error } = await api.PUT('/api/v1/admin/accounts/{account_id}/password', {
        params: { path: { account_id: id } },
        body: { password },
      })
      if (error) throw error
    },
    onSuccess: () => {
      setDone(true)
      setOpen(false)
      setPassword('')
    },
  })
  if (!open) {
    return (
      <>
        {done && <span role="status" className="text-sm text-teal-900">Password changed</span>}
        <Button variant="secondary" onClick={() => { setOpen(true); setDone(false) }}>Set password</Button>
      </>
    )
  }
  return (
    <form
      className="flex w-full flex-wrap items-center gap-2 sm:w-auto"
      onSubmit={(event) => {
        event.preventDefault()
        if (password.length >= MIN) reset.mutate()
      }}
    >
      <label className="sr-only" htmlFor={`pw-${id}`}>New password for {email}</label>
      <input id={`pw-${id}`} className={`${inputClass} sm:w-48`} type="password" minLength={MIN} required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="New password" autoComplete="new-password" />
      <Button type="submit" disabled={reset.isPending || password.length < MIN}>Save</Button>
      <Button variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>
      {reset.isError && (
        <p role="alert" className="w-full text-sm text-red-800">
          {errorMessage(reset.error, 'Could not change the password.')}
        </p>
      )}
    </form>
  )
}
