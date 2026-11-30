import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Fragment, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { KindIcon } from '../components/KindIcon'
import { PageHeader } from '../components/PageHeader'
import { readerUrl } from '../components/ReadingLink'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { cardClass, inputClass, plural } from '../lib/styles'

type Hit = { lessonId: string; lessonTitle: string; materialId?: string | null; sourceName: string; sectionIndex: number; sectionLabel: string; snippet: string; matchCount: number }

function Snippet({ text, query }: { text: string; query: string }) {
  const words = query.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const parts = text.split(new RegExp(`(${words.join('\\s+')})`, 'gi'))
  return (
    <>
      {parts.map((part, i) =>
        i % 2 ? <mark key={i} className="rounded-sm bg-highlight px-0.5 text-ink">{part}</mark> : <Fragment key={i}>{part}</Fragment>,
      )}
    </>
  )
}

export default function Search() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const [draft, setDraft] = useState(q)
  const results = useQuery({
    queryKey: ['search', q],
    enabled: q.trim().length >= 2,
    placeholderData: keepPreviousData,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/search', { params: { query: { q } } })
      if (error || !data) throw error ?? new Error('Search failed.')
      return data
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    const next = draft.trim()
    setParams(next ? { q: next } : {})
  }

  // Group hits by lesson, keeping the server's order.
  const groups: { lessonId: string; lessonTitle: string; hits: Hit[] }[] = []
  for (const hit of results.data?.items ?? []) {
    const group = groups.find((g) => g.lessonId === hit.lessonId)
    if (group) group.hits.push(hit)
    else groups.push({ lessonId: hit.lessonId, lessonTitle: hit.lessonTitle, hits: [hit] })
  }
  const tooShort = draft.trim().length > 0 && draft.trim().length < 2

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title="Search" />
      <p className="mb-5 max-w-2xl text-sm text-slate-600">Find a case, a definition or a phrase in every reading and note across your lessons.</p>
      <form role="search" onSubmit={submit} className={`mb-6 flex flex-wrap items-end gap-3 p-4 sm:p-5 ${cardClass}`}>
        <div className="min-w-0 flex-1 basis-64">
          <label htmlFor="search-q" className="mb-1.5 block text-sm font-semibold text-ink">Search your materials</label>
          <input
            id="search-q"
            type="search"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="e.g. promissory estoppel"
            autoFocus
            maxLength={200}
            aria-describedby={tooShort ? 'search-hint' : undefined}
            className={inputClass}
          />
          {tooShort && <p id="search-hint" className="mt-1 text-xs text-slate-600">Type at least 2 characters.</p>}
        </div>
        <Button type="submit" disabled={draft.trim().length < 2}>Search</Button>
      </form>

      <div aria-live="polite" aria-busy={results.isFetching}>
        {!q ? (
          <p className="text-sm text-slate-600">Results show the page or paragraph where each match appears. Open one to read it in place.</p>
        ) : results.isPending ? (
          <Spinner label="Searching…" />
        ) : results.isError ? (
          <p role="alert" className="text-red-700">{errorMessage(results.error)}</p>
        ) : !groups.length ? (
          <div className={`p-8 text-center ${cardClass}`}>
            <p className="font-semibold text-ink">No matches for "{q}"</p>
            <p className="mt-1 text-sm text-slate-600">Check the spelling, or try a shorter phrase. Scanned pages are searchable once their text is read.</p>
          </div>
        ) : (
          <>
            <p className="mb-4 text-sm text-slate-600">
              {plural(results.data.items.length, 'match', 'matches')} in {plural(groups.length, 'lesson')}
              {results.data.truncated && ' (showing the first 50; refine the search to narrow it down)'}
            </p>
            <div className="space-y-6">
              {groups.map((group) => (
                <section key={group.lessonId} aria-labelledby={`g-${group.lessonId}`} className={`p-5 sm:p-6 ${cardClass}`}>
                  <h2 id={`g-${group.lessonId}`} className="mb-3 text-lg font-semibold text-ink">
                    <Link to={`/lessons/${group.lessonId}`} className="hover:underline">{group.lessonTitle}</Link>
                  </h2>
                  <ul className="divide-y divide-slate-200">
                    {group.hits.map((hit) => (
                      <li key={`${hit.materialId ?? 'notes'}-${hit.sectionIndex}`} className="py-3">
                        <Link
                          to={readerUrl(hit.lessonId, hit.materialId ?? 'notes', { section: hit.sectionIndex, q })}
                          className="group flex gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand"
                        >
                          <KindIcon kind={hit.materialId ? (/\.pdf$/i.test(hit.sourceName) ? 'pdf' : /\.docx$/i.test(hit.sourceName) ? 'docx' : 'text') : 'notes'} />
                          <span className="min-w-0 flex-1">
                            <span className="block text-sm font-semibold text-ink group-hover:underline">
                              {hit.sourceName} · {hit.sectionLabel}
                              {hit.matchCount > 1 && <span className="ml-2 font-normal text-slate-600">{hit.matchCount} matches</span>}
                            </span>
                            <span className="mt-1 block text-sm leading-6 text-slate-700"><Snippet text={hit.snippet} query={q} /></span>
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
