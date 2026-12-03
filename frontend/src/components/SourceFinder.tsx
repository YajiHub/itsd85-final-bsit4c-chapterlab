import { useMutation, useQuery } from '@tanstack/react-query'
import { useId, useState, type Dispatch, type FormEvent, type SetStateAction } from 'react'
import { api, apiError } from '../api/client'
import type { components } from '../api/schema'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'
import { toast } from '../lib/toast'
import { Button } from './Button'
import { Spinner } from './Spinner'

type Candidate = components['schemas']['SourceCandidate']

const REASONS: Record<NonNullable<Candidate['reason']>, string> = {
  licence_not_allowed: "Can't be added: its licence doesn't allow reuse.",
  no_full_text: "Can't be added: no full text is available.",
}

export type FinderState = {
  text: string
  query: string | null
  added: Set<string>
  expanded: boolean | null // null: follow the `open` prop
}

/** Owned by the lesson page, so results survive the page switching layout after the first add. */
// oxlint-disable-next-line react/only-export-components -- hook lives beside SourceFinder
export function useFinderState(title: string) {
  return useState<FinderState>(() => ({ text: title, query: null, added: new Set(), expanded: null }))
}

/**
 * Search open access sources (CORE) and add the ones whose licence allows reuse. The query box
 * starts with the lesson title; nothing else from the lesson is sent.
 */
export function SourceFinder({
  lessonId,
  open = false,
  state,
  setState,
  onAdded,
}: {
  lessonId: string
  open?: boolean
  state: FinderState
  setState: Dispatch<SetStateAction<FinderState>>
  onAdded: () => unknown
}) {
  const headingId = useId()
  const inputId = useId()
  const bodyId = useId()
  const { text, query, added } = state
  const expanded = state.expanded ?? open
  const update = (patch: Partial<FinderState>) => setState((prev) => ({ ...prev, ...patch }))
  const markAdded = (id: string) => setState((prev) => ({ ...prev, added: new Set(prev.added).add(id) }))

  const results = useQuery({
    queryKey: ['sources', lessonId, query],
    enabled: query !== null,
    retry: false,
    staleTime: 5 * 60_000,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/v1/lessons/{lesson_id}/sources/search', {
        params: { path: { lesson_id: lessonId }, query: { q: query ?? '' } },
      })
      if (error || !data) throw { ...apiError(error), status: response.status }
      return data
    },
  })

  const add = useMutation({
    mutationFn: async (item: Candidate) => {
      const { data, error, response } = await api.POST('/api/v1/lessons/{lesson_id}/sources', {
        params: { path: { lesson_id: lessonId } },
        body: { provider: 'core', id: item.id },
      })
      if (error || !data) throw { ...apiError(error), status: response.status }
      return data
    },
    onSuccess: async (material, item) => {
      markAdded(item.id)
      toast({ tone: 'success', title: 'Source added', body: material.name })
      await onAdded()
    },
    onError: (error, item) => {
      if (apiError(error)?.code === 'conflict') markAdded(item.id)
      toast({ tone: 'error', title: 'Could not add this source', body: errorMessage(error) })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    const q = text.trim()
    if (!q) return
    // Same words as last time: search again (after an error, or for fresh results).
    if (q === query) void results.refetch()
    else update({ query: q })
  }

  return (
    <section aria-labelledby={headingId} className="rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <div className="flex items-center justify-between gap-3">
        <h2 id={headingId} className="text-lg font-semibold text-ink">Find sources</h2>
        <Button variant="ghost" className="!min-h-9 !px-2.5 text-xs" aria-expanded={expanded} aria-controls={bodyId} onClick={() => update({ expanded: !expanded })}>
          {expanded ? 'Hide' : 'Show'}
        </Button>
      </div>
      {expanded && (
        <div id={bodyId} className="mt-2">
          <p className="text-sm text-slate-600">
            Searches open access papers, theses and reports from university and research repositories (CORE). Not Wikipedia, not the open web.
          </p>
          <form onSubmit={submit} className="mt-4 flex flex-col gap-2 sm:flex-row" role="search">
            <label htmlFor={inputId} className="sr-only">Search for sources</label>
            <input
              id={inputId}
              type="search"
              value={text}
              maxLength={200}
              onChange={(e) => update({ text: e.target.value })}
              className={`${inputClass} min-w-0 flex-1`}
            />
            <Button type="submit" disabled={!text.trim() || results.isFetching}>Search</Button>
          </form>
          <p className="mt-2 text-xs text-slate-500">Only what you type here is sent. Your notes and files stay in ChapterLab.</p>

          <div className="mt-4" aria-live="polite">
            {results.isFetching ? (
              <Spinner label="Searching sources…" />
            ) : results.isError ? (
              <p role="alert" className="text-sm text-red-700">{errorMessage(results.error, 'Source search failed. Try again later.')}</p>
            ) : results.data ? (
              results.data.items.length ? (
                <ul className="space-y-3">
                  {results.data.items.map((item) => (
                    <SourceRow
                      key={item.id}
                      item={item}
                      added={added.has(item.id)}
                      adding={add.isPending && add.variables?.id === item.id}
                      onAdd={() => add.mutate(item)}
                    />
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-600">No open access sources matched. Try fewer or broader words.</p>
              )
            ) : null}
          </div>
        </div>
      )}
    </section>
  )
}

function SourceRow({ item, added, adding, onAdd }: { item: Candidate; added: boolean; adding: boolean; onAdd: () => void }) {
  const meta = [item.type, item.year ? String(item.year) : null, item.authors.slice(0, 3).join('; ') + (item.authors.length > 3 ? ' and others' : ''), item.repository]
    .filter(Boolean)
    .join(' · ')
  return (
    <li className="rounded-xl border border-line p-4">
      <p className="break-words font-semibold leading-snug text-ink">{item.title}</p>
      {meta && <p className="mt-1 break-words text-xs text-slate-600">{meta}</p>}
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2 text-xs">
        <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">{item.licenceLabel ?? 'Licence unknown'}</span>
        {item.allowed ? (
          <span className="text-teal-800">Full text available</span>
        ) : (
          <span className="text-slate-700">{item.reason ? REASONS[item.reason] : null}</span>
        )}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        {item.allowed && (
          <Button
            variant={added ? 'secondary' : 'primary'}
            className="!min-h-9 text-xs"
            disabled={added || adding}
            onClick={onAdd}
            aria-label={added ? 'Added' : `Add ${item.title} to lesson`}
          >
            {added ? 'Added' : adding ? 'Adding…' : 'Add to lesson'}
          </Button>
        )}
        {!item.allowed && item.url && (
          <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-sm font-medium text-indigo-700 underline underline-offset-2">
            Open link
          </a>
        )}
      </div>
    </li>
  )
}
