import { useQuery } from '@tanstack/react-query'
import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api/client'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'
import { Button } from './Button'
import { ListenButton, TeacherLectureButton } from './ListenButton'
import { Spinner } from './Spinner'
import { withoutMarkup } from '../lib/headings'
import { SourceCredit } from './SourceCredit'

type Section = { label: string; text: string }

/** Same paragraph split the server uses for notes (search results and study parts). */
function noteSections(notes: string): Section[] {
  return notes
    .split(/\n\s*\n/)
    .filter((block) => block.trim())
    .map((text, i) => ({ label: `Paragraph ${i + 1}`, text }))
}

const squash = (text: string) => text.replace(/\s+/g, ' ').trim().toLowerCase()
const escapeRegExp = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** Regex that matches `phrase` with any run of whitespace between its words. */
function phrasePattern(phrase: string) {
  const words = phrase.trim().split(/\s+/).filter(Boolean).map(escapeRegExp)
  return words.length ? new RegExp(`(${words.join('\\s+')})`, 'gi') : null
}

/** Find which section holds a passage; long quotes fall back to their opening words. */
function locate(sections: Section[], passage: string): number | undefined {
  const target = squash(passage)
  if (!target) return undefined
  for (const probe of [target, target.slice(0, 80), target.split(' ').slice(0, 8).join(' ')]) {
    const index = sections.findIndex((s) => squash(s.text).includes(probe))
    if (index >= 0) return index
  }
  return undefined
}

function Highlighted({ text, pattern }: { text: string; pattern: RegExp | null }) {
  if (!pattern) return <>{text}</>
  const parts = text.split(pattern)
  return (
    <>
      {parts.map((part, i) =>
        i % 2 ? (
          <mark key={i} className="rounded-sm bg-highlight px-0.5 text-ink">
            {part}
          </mark>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  )
}

/**
 * Full-screen reader for one material (or the lesson notes): search inside it, and open at a
 * given page with a passage highlighted, for search results and "show in reading" links.
 */
export function MaterialViewer({
  lessonId,
  materialId,
  notes,
  section,
  highlight,
  onClose,
}: {
  lessonId: string
  materialId: string | 'notes'
  notes?: string
  section?: number
  highlight?: string
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const body = useRef<HTMLDivElement>(null)
  const isNotes = materialId === 'notes'
  const [query, setQuery] = useState('')
  const material = useQuery({
    queryKey: ['lessons', 'material', materialId],
    enabled: !isNotes,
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

  const all = useMemo<Section[]>(
    () => (isNotes ? noteSections(notes ?? '') : (material.data?.sections ?? [])),
    [isNotes, notes, material.data],
  )
  const focus = useMemo(() => {
    if (section !== undefined && all[section]) return section
    return highlight ? locate(all, highlight) : undefined
  }, [all, section, highlight])

  const sections = useMemo(() => {
    const indexed = all.map((s, i) => ({ ...s, i })).filter((s) => s.text.trim())
    const q = squash(query)
    return q ? indexed.filter((s) => squash(s.text).includes(q)) : indexed
  }, [all, query])

  const pattern = useMemo(() => phrasePattern(query.trim() || highlight || ''), [query, highlight])

  // Jump to the focused page once it has rendered.
  useEffect(() => {
    if (focus === undefined || query) return
    const target = body.current?.querySelector<HTMLElement>(`[data-section="${focus}"]`)
    target?.scrollIntoView({ block: 'start' })
    target?.focus({ preventScroll: true })
  }, [focus, query, sections.length])

  const name = isNotes ? 'Your notes' : (material.data?.name ?? 'Material')
  const unit = isNotes ? 'paragraphs' : material.data?.kind === 'pdf' ? 'pages' : 'sections'
  const loading = !isNotes && material.isPending
  const failed = !isNotes && material.isError
  const activeSection = focus !== undefined ? all[focus] : undefined
  const activeTitle = activeSection ? `${name} — ${activeSection.label}` : name
  const listenText = useMemo(() => {
    if (activeSection) return withoutMarkup(activeSection.text)
    return sections.map((s) => `${s.label}. ${withoutMarkup(s.text)}`).join('\n\n')
  }, [activeSection, sections])

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="viewer-title"
      className="m-auto h-[min(52rem,calc(100dvh-2rem))] w-[min(56rem,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-line bg-surface p-0 text-ink shadow-2xl"
    >
      <div className="flex h-full flex-col">
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 p-4 sm:px-6">
          <h2 id="viewer-title" className="min-w-0 flex-1 break-words font-semibold">{name}</h2>
          {!loading && !failed && sections.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <ListenButton title={activeTitle} text={listenText} compact />
              <TeacherLectureButton
                title={activeTitle}
                lessonId={lessonId}
                materialId={isNotes ? undefined : materialId}
                sectionIndex={isNotes ? undefined : focus}
                compact
              />
            </div>
          )}
          <label className="sr-only" htmlFor="viewer-search">Search in this material</label>
          <input id="viewer-search" type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search in this material" className={`${inputClass} !min-h-10 max-w-64 text-sm`} />
          <Button variant="secondary" onClick={() => dialog.current?.close()} autoFocus>Close</Button>
          {!isNotes && material.data?.source && <SourceCredit source={material.data.source} className="basis-full" />}
        </div>
        <div ref={body} className="flex-1 overflow-y-auto p-4 sm:p-6">
          {loading ? (
            <Spinner label="Opening material…" />
          ) : failed ? (
            <p role="alert" className="text-red-700">{errorMessage(material.error)}</p>
          ) : (
            <>
              <p className="mb-4 text-xs text-slate-600" aria-live="polite">
                {query.trim()
                  ? `${sections.length} ${sections.length === 1 ? 'match' : 'matches'}`
                  : focus !== undefined
                    ? `Showing ${all[focus].label} of ${all.length} ${unit}`
                    : `${sections.length} ${unit} with text`}
              </p>
              <ol className="space-y-6">
                {sections.map((s) => (
                  <li
                    key={s.i}
                    data-section={s.i}
                    tabIndex={-1}
                    className={`scroll-mt-4 rounded-xl focus:outline-none ${s.i === focus && !query ? '-mx-3 bg-sunken p-3 ring-2 ring-brand/40' : ''}`}
                  >
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <p className="eyebrow text-indigo-700">{s.label}</p>
                      <ListenButton
                        title={`${name} — ${s.label}`}
                        text={withoutMarkup(s.text)}
                        compact
                      />
                    </div>
                    <div className="whitespace-pre-wrap font-display text-[0.97rem] leading-8 text-slate-800">
                      <Highlighted text={withoutMarkup(s.text)} pattern={s.i === focus || query ? pattern : null} />
                    </div>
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
