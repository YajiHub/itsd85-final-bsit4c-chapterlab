import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'
import { Button } from './Button'

export function DeleteAccountDialog({
  open,
  onClose,
  onDeleted,
}: {
  open: boolean
  onClose: () => void
  onDeleted: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    const el = dialog.current
    if (!el) return
    if (open && !el.open) {
      el.showModal()
    } else if (!open && el.open) {
      el.close()
    }
  }, [open])

  function handleClose() {
    if (submitting) return
    setPassword('')
    setError(null)
    dialog.current?.close()
    onClose()
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!password || submitting) return
    setSubmitting(true)
    setError(null)
    try {
      const { error: apiErr } = await api.POST('/api/v1/auth/me/delete', {
        body: { password },
      })
      if (apiErr) {
        setError(errorMessage(apiErr, 'Could not delete your account. Please try again.'))
        return
      }
      setPassword('')
      setError(null)
      dialog.current?.close()
      onDeleted()
    } catch (err) {
      setError(errorMessage(err, 'Could not delete your account. Please try again.'))
    } finally {
      setSubmitting(false)
    }
  }

  if (!open) return null

  return (
    <dialog
      ref={dialog}
      aria-labelledby="delete-account-title"
      onCancel={(event) => {
        event.preventDefault()
        handleClose()
      }}
      className="m-auto w-[min(28rem,calc(100vw-2rem))] rounded-2xl border border-line bg-surface p-0 text-ink shadow-2xl"
    >
      <form onSubmit={handleSubmit} className="p-6">
        <h2 id="delete-account-title" className="text-lg font-semibold text-ink">
          Delete your account?
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-600">
          This action cannot be undone. All of your lessons, uploaded materials, study packs, exam history, and review
          cards will be permanently deleted.
        </p>

        {error && (
          <p role="alert" className="mt-4 rounded-md bg-red-50 p-3 text-sm text-red-800">
            {error}
          </p>
        )}

        <div className="mt-4 space-y-1.5">
          <label htmlFor="delete-account-password" className="block text-sm font-medium text-ink">
            Current password
          </label>
          <input
            id="delete-account-password"
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            disabled={submitting}
            className={inputClass}
          />
        </div>

        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button variant="secondary" onClick={handleClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" disabled={submitting || !password}>
            {submitting ? 'Deleting…' : 'Delete my account'}
          </Button>
        </div>
      </form>
    </dialog>
  )
}
