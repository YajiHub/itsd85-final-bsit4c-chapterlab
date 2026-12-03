import { Link } from 'react-router-dom'
import { useParts } from '../lib/lessons'
import { linkClass } from '../lib/styles'

/** Where a question came from: its lesson and study part label. */
export type ReadingSource = { lessonId: string; label?: string | null }

/** Lesson page URL that opens the reader at a passage. */
// oxlint-disable-next-line react/only-export-components -- helper lives beside ReadingLink
export function readerUrl(lessonId: string, read: string, opts: { section?: number; q?: string } = {}) {
  const params = new URLSearchParams({ read })
  if (opts.section !== undefined) params.set('section', String(opts.section))
  if (opts.q) params.set('q', opts.q.slice(0, 300))
  return `/lessons/${lessonId}?${params}`
}

/**
 * "Open in reading" for a quoted passage: finds the material behind the pack's study part and
 * opens the lesson reader with the quote highlighted on its page.
 */
export function ReadingLink({ source, quote }: { source: ReadingSource; quote: string }) {
  const parts = useParts(source.lessonId)
  const list = parts.data?.parts ?? []
  // Packs made before study parts existed have no label; they covered part 1.
  const part = source.label ? list.find((p) => p.label === source.label) : list[0]
  const notesPart = part ? part.materialId == null : source.label?.startsWith('Your notes')
  const read = part?.materialId ?? (notesPart ? 'notes' : undefined)
  if (parts.isPending) return null
  const to = read ? readerUrl(source.lessonId, read, { q: quote }) : `/lessons/${source.lessonId}`
  return (
    <Link to={to} className={`${linkClass} inline-flex items-center gap-1.5 text-sm`}>
      <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" className="size-4" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M2 3.5h4.5A1.5 1.5 0 0 1 8 5v8a1.5 1.5 0 0 0-1.5-1.5H2zm12 0H9.5A1.5 1.5 0 0 0 8 5v8a1.5 1.5 0 0 1 1.5-1.5H14z" />
      </svg>
      {read ? 'Open in the reading' : 'Open lesson'}
      {part && <span className="sr-only">, {part.label}</span>}
    </Link>
  )
}
