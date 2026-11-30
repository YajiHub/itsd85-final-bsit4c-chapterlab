import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Button } from './Button'

type Options = {
  title: string
  body?: ReactNode
  confirmLabel: string
  tone?: 'danger' | 'primary'
}

/**
 * Accessible replacement for window.confirm: a modal <dialog> with focus trapped by the browser,
 * Escape to cancel, and the safe choice focused first.
 */
export function useConfirm(): [ReactNode, (options: Options) => Promise<boolean>] {
  const [options, setOptions] = useState<Options | null>(null)
  const resolver = useRef<(value: boolean) => void>(null)
  const dialog = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    if (options && dialog.current && !dialog.current.open) dialog.current.showModal()
  }, [options])

  const close = useCallback((value: boolean) => {
    dialog.current?.close()
    resolver.current?.(value)
    resolver.current = null
    setOptions(null)
  }, [])

  const confirm = useCallback((next: Options) => {
    setOptions(next)
    return new Promise<boolean>((resolve) => {
      resolver.current = resolve
    })
  }, [])

  const element = options && (
    <dialog
      ref={dialog}
      aria-labelledby="confirm-title"
      onCancel={(event) => {
        event.preventDefault()
        close(false)
      }}
      className="m-auto w-[min(28rem,calc(100vw-2rem))] rounded-2xl border border-line bg-surface p-0 text-ink shadow-2xl"
    >
      <div className="p-6">
        <h2 id="confirm-title" className="text-lg font-semibold text-ink">
          {options.title}
        </h2>
        {options.body && <div className="mt-2 text-sm leading-relaxed text-slate-600">{options.body}</div>}
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button variant="secondary" autoFocus onClick={() => close(false)}>
            Cancel
          </Button>
          <Button variant={options.tone === 'danger' ? 'dangerSolid' : 'primary'} onClick={() => close(true)}>
            {options.confirmLabel}
          </Button>
        </div>
      </div>
    </dialog>
  )

  return [element, confirm]
}
