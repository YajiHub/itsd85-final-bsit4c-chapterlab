import { useCallback, useId, useRef, useState } from 'react'
import { errorMessage } from '../lib/errors'
import { uploadMaterial } from '../lib/lessons'
import { ACCEPT, readMaterial, type ReadMaterial } from '../lib/materials'
import { formatChars, plural } from '../lib/styles'
import { Button } from './Button'
import { KindIcon } from './KindIcon'

type Status = 'reading' | 'ready' | 'uploading' | 'done' | 'error'

export type QueueItem = {
  key: string
  name: string
  status: Status
  progress?: string
  material?: ReadMaterial
  error?: string
}

/**
 * Reads files into text (in the browser) and uploads them as lesson materials.
 * In "direct" mode files upload as soon as they are read; otherwise they wait for uploadAll().
 */
// oxlint-disable-next-line react/only-export-components -- hook lives beside MaterialUploader
export function useMaterialQueue({ lessonId, onUploaded }: { lessonId?: string; onUploaded?: () => void } = {}) {
  const [items, setItems] = useState<QueueItem[]>([])
  const patch = useCallback((key: string, next: Partial<QueueItem>) => {
    setItems((list) => list.map((item) => (item.key === key ? { ...item, ...next } : item)))
  }, [])

  const upload = useCallback(
    async (key: string, material: ReadMaterial, target: string) => {
      patch(key, { status: 'uploading', progress: `Saving ${formatChars(material.charCount)}…`, error: undefined })
      try {
        await uploadMaterial(target, { name: material.name, kind: material.kind, sections: material.sections })
        patch(key, { status: 'done', progress: undefined })
        onUploaded?.()
        return true
      } catch (error) {
        patch(key, { status: 'error', progress: undefined, error: errorMessage(error, 'Could not save this material.') })
        return false
      }
    },
    [patch, onUploaded],
  )

  const addFiles = useCallback(
    async (files: File[]) => {
      const added = files.map((file) => ({ file, key: `${file.name}-${file.size}-${crypto.randomUUID()}` }))
      setItems((list) => [...list, ...added.map(({ file, key }) => ({ key, name: file.name, status: 'reading' as const, progress: 'Reading…' }))])
      // Read one at a time: big PDFs are memory hungry.
      for (const { file, key } of added) {
        try {
          const material = await readMaterial(file, (done, total, phase) => {
            if (phase === 'ocr') patch(key, { progress: `Recognising scanned page ${done.toLocaleString()} of ${total.toLocaleString()}` })
            else if (done % 5 === 0 || done === total) patch(key, { progress: `Reading page ${done.toLocaleString()} of ${total.toLocaleString()}` })
          })
          patch(key, { status: 'ready', material, progress: undefined })
          if (lessonId) await upload(key, material, lessonId)
        } catch (error) {
          patch(key, { status: 'error', progress: undefined, error: errorMessage(error, 'Could not read this file.') })
        }
      }
    },
    [lessonId, patch, upload],
  )

  const uploadAll = useCallback(
    async (target: string) => {
      let ok = true
      for (const item of items) {
        if (item.status === 'ready' && item.material) ok = (await upload(item.key, item.material, target)) && ok
      }
      return ok
    },
    [items, upload],
  )

  const retry = useCallback(
    (key: string) => {
      const item = items.find((i) => i.key === key)
      if (item?.material && lessonId) void upload(key, item.material, lessonId)
    },
    [items, lessonId, upload],
  )

  const remove = useCallback((key: string) => setItems((list) => list.filter((item) => item.key !== key)), [])
  const clearDone = useCallback(() => setItems((list) => list.filter((item) => item.status !== 'done')), [])
  const busy = items.some((item) => item.status === 'reading' || item.status === 'uploading')
  return { items, addFiles, uploadAll, retry, remove, clearDone, busy }
}

export function MaterialDropzone({ onFiles, disabled, compact = false }: { onFiles: (files: File[]) => void; disabled?: boolean; compact?: boolean }) {
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  return (
    <div
      className={`flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed text-center transition-colors ${compact ? 'px-4 py-5' : 'min-h-48 px-5 py-8'} ${dragging ? 'border-brand bg-indigo-50' : 'border-slate-300 bg-sunken'}`}
      onDragOver={(event) => {
        event.preventDefault()
        if (!disabled) setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault()
        setDragging(false)
        if (!disabled) onFiles(Array.from(event.dataTransfer.files))
      }}
    >
      {!compact && (
        <span className="grid size-12 place-items-center rounded-xl bg-surface text-indigo-600 shadow-sm" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" className="size-6">
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m-4 4 4-4 4 4M4 16v4h16v-4" />
          </svg>
        </span>
      )}
      <div>
        <p className="font-semibold text-ink">{compact ? 'Add more materials' : 'Drop readings, slides or handouts'}</p>
        <p className="mt-1 text-xs leading-relaxed text-slate-600">
          PDF, Word, text or Markdown · up to 150 MB and 2,000 pages each · several at once
        </p>
      </div>
      <input
        id={id}
        ref={input}
        type="file"
        multiple
        accept={ACCEPT}
        className="sr-only"
        tabIndex={-1}
        aria-label="Choose material files"
        disabled={disabled}
        onChange={(event) => {
          onFiles(Array.from(event.target.files ?? []))
          event.target.value = ''
        }}
      />
      <Button variant="secondary" disabled={disabled} onClick={() => input.current?.click()}>
        Browse files
      </Button>
    </div>
  )
}

const STATUS_TEXT: Record<Status, string> = {
  reading: 'Reading',
  ready: 'Ready to save',
  uploading: 'Saving',
  done: 'Saved',
  error: 'Needs attention',
}

export function MaterialQueue({ items, onRemove, onRetry }: { items: QueueItem[]; onRemove: (key: string) => void; onRetry?: (key: string) => void }) {
  if (!items.length) return null
  return (
    <ul className="space-y-2" aria-label="Files being added">
      {items.map((item) => {
        const m = item.material
        return (
          <li key={item.key} className="flex items-start gap-3 rounded-xl border border-line bg-surface p-3">
            <KindIcon kind={m?.kind ?? 'text'} />
            <div className="min-w-0 flex-1">
              <p className="break-words text-sm font-semibold text-ink">{item.name}</p>
              <p className="mt-0.5 text-xs text-slate-600" aria-live="polite">
                <span className={item.status === 'error' ? 'font-semibold text-red-700' : item.status === 'done' ? 'font-semibold text-teal-800' : 'font-medium'}>
                  {STATUS_TEXT[item.status]}
                </span>
                {item.progress && ` · ${item.progress}`}
                {m && item.status !== 'error' && ` · ${plural(m.sections.length, m.kind === 'pdf' ? 'page' : 'section')} · ${formatChars(m.charCount)}`}
              </p>
              {m?.warning && <p className="mt-1 text-xs text-amber-900">{m.warning}</p>}
              {item.error && <p className="mt-1 text-xs text-red-700">{item.error}</p>}
              {(item.status === 'reading' || item.status === 'uploading') && (
                <div className="progress-indeterminate mt-2 h-1 rounded-full bg-slate-200" aria-hidden="true" />
              )}
            </div>
            <div className="flex shrink-0 gap-1">
              {item.status === 'error' && item.material && onRetry && (
                <Button variant="ghost" className="!min-h-8 !px-2 text-xs" onClick={() => onRetry(item.key)}>
                  Retry
                </Button>
              )}
              {item.status !== 'uploading' && item.status !== 'reading' && (
                <Button variant="ghost" className="!min-h-8 !px-2 text-xs" onClick={() => onRemove(item.key)} aria-label={`Remove ${item.name} from the list`}>
                  {item.status === 'done' ? 'Hide' : 'Remove'}
                </Button>
              )}
            </div>
          </li>
        )
      })}
    </ul>
  )
}
