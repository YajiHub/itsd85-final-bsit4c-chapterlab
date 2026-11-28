import { useQuery } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api/client'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'
import { Button } from './Button'
import { Spinner } from './Spinner'

/** Full-screen reader for one material: jump to a page and search inside it. */
export function MaterialViewer({ lessonId, materialId, onClose }: { lessonId: string; materialId: string; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [query, setQuery] = useState('')
  const material = useQuery({
    queryKey: ['lessons', 'material', materialId],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/lessons/{lesson_id}/materials/{material_id}', {
        params: { path: { lesson_id: lessonId, material_id: materialId } },
      })
      if (error || !data) throw error ?? new Error('Could not open this material.')
      return data
    },
  })

  useEffect(() => {
    dialog.current?.showModal()
  }, [])

  const sections = useMemo(() => {
    const all = (material.data?.sections ?? []).map((s, i) => ({ ...s, i })).filter((s) => s.text.trim())
    const q = query.trim().toLowerCase()
    return q ? all.filter((s) => s.text.toLowerCase().includes(q)) : all
  }, [material.data, query])

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="viewer-title"
      className="m-auto h-[min(52rem,calc(100dvh-2rem))] w-[min(56rem,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-line bg-surface p-0 text-ink shadow-2xl"
    >
      <div className="flex h-full flex-col">
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 p-4 sm:px-6">
          <h2 id="viewer-title" className="min-w-0 flex-1 break-words font-semibold">{material.data?.name ?? 'Material'}</h2>
          <label className="sr-only" htmlFor="viewer-search">Search in this material</label>
          <input id="viewer-search" type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search in this material" className={`${inputClass} !min-h-10 max-w-64 text-sm`} />
          <Button variant="secondary" onClick={() => dialog.current?.close()} autoFocus>Close</Button>
        </div>
        <div className="flex-1 overflow-y-auto p-4 sm:p-6">
          {material.isPending ? (
            <Spinner label="Opening material…" />
          ) : material.isError ? (
            <p role="alert" className="text-red-700">{errorMessage(material.error)}</p>
          ) : (
            <>
              <p className="mb-4 text-xs text-slate-600" aria-live="polite">
                {query.trim() ? `${sections.length} ${sections.length === 1 ? 'match' : 'matches'}` : `${sections.length} ${material.data.kind === 'pdf' ? 'pages' : 'sections'} with text`}
              </p>
              <ol className="space-y-6">
                {sections.map((s) => (
                  <li key={s.i}>
                    <p className="eyebrow mb-2 text-indigo-700">{s.label}</p>
                    <div className="whitespace-pre-wrap font-display text-[0.97rem] leading-8 text-slate-800">{s.text}</div>
                  </li>
                ))}
              </ol>
            </>
          )}
        </div>
      </div>
    </dialog>
  )
}
