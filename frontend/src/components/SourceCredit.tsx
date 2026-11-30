import type { components } from '../api/schema'

type Source = components['schemas']['MaterialSource']

/** Attribution for an imported source: who wrote it, when, under which licence, and where it lives. */
export function SourceCredit({ source, title, className = '' }: { source: Source; title?: string; className?: string }) {
  const parts = [title, source.authors.join('; '), source.year ? String(source.year) : null, source.type].filter(Boolean)
  return (
    <p role="note" aria-label="Source credit" className={`text-xs leading-5 text-slate-600 ${className}`}>
      {parts.join(' · ')}
      {parts.length > 0 && ' · '}
      <span className="font-semibold text-slate-700">{source.licenceLabel}</span>
      {source.url && (
        <>
          {' · '}
          <a href={source.url} target="_blank" rel="noopener noreferrer" className="font-medium text-indigo-700 underline underline-offset-2">
            Open original
          </a>
        </>
      )}
    </p>
  )
}
