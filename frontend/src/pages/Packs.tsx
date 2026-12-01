import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { refreshLibrary } from '../lib/lessons'
import { dateFmt } from '../lib/study'
import { buttonClass, inputClass, linkClass } from '../lib/styles'
import { toast } from '../lib/toast'

export default function Packs() {
  const [params, setParams] = useSearchParams()
  const page = Math.max(1, Number(params.get('page')) || 1)
  const q = params.get('q') ?? ''
  const sort = params.get('sort') === 'oldest' ? 'oldest' : 'newest'
  const lessonId = params.get('lessonId') || undefined
  const showArchived = params.get('archived') === 'true'
  const [search, setSearch] = useState(q)
  const [syncedQuery, setSyncedQuery] = useState(q)
  if (syncedQuery !== q) {
    setSyncedQuery(q)
    setSearch(q)
  }
  const cache = useQueryClient()
  function update(values: Record<string, string>) {
    setParams((previous) => {
      const next = new URLSearchParams(previous)
      for (const [key, value] of Object.entries(values)) {
        if (value) next.set(key, value)
        else next.delete(key)
      }
      return next
    })
  }
  const packs = useQuery({
    queryKey: ['packs', { page, q, sort, lessonId, archived: showArchived }],
    placeholderData: keepPreviousData,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/packs', {
        params: { query: { page, q: q || undefined, sort, lessonId, archived: showArchived } },
      })
      if (error || !data) throw error ?? new Error('Could not load study packs.')
      return data
    },
  })
  // Lesson titles and pack counts for the groups and the lesson filter.
  const lessons = useQuery({
    queryKey: ['lessons', 'for-packs'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/lessons', { params: { query: { page: 1, limit: 100 } } })
      if (error || !data) throw error ?? new Error('Could not load lessons.')
      return data.data
    },
  })
  const lessonById = new Map((lessons.data ?? []).map((lesson) => [lesson.id, lesson]))
  const [dialog, confirm] = useConfirm()
  const remove = useMutation({
    mutationFn: async (id: string) => {
      const { error } = await api.DELETE('/api/v1/packs/{pack_id}', {
        params: { path: { pack_id: id } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      if (packs.data?.data.length === 1 && page > 1) update({ page: String(page - 1) })
      await refreshLibrary(cache)
    },
  })
  const restore = useMutation({
    mutationFn: async (id: string) => {
      const { error } = await api.POST('/api/v1/packs/{pack_id}/restore', {
        params: { path: { pack_id: id } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      if (packs.data?.data.length === 1 && page > 1) update({ page: String(page - 1) })
      await Promise.all([
        cache.invalidateQueries({ queryKey: ['packs'] }),
        cache.invalidateQueries({ queryKey: ['lessons'] }),
      ])
    },
    onError: (error) => {
      toast({ tone: 'error', title: 'Could not restore study pack', body: errorMessage(error) })
    },
  })
  const permanentDelete = useMutation({
    mutationFn: async (id: string) => {
      const { error } = await api.DELETE('/api/v1/packs/{pack_id}', {
        params: { path: { pack_id: id }, query: { permanent: true } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      if (packs.data?.data.length === 1 && page > 1) update({ page: String(page - 1) })
      await Promise.all([
        cache.invalidateQueries({ queryKey: ['packs'] }),
        cache.invalidateQueries({ queryKey: ['lessons'] }),
      ])
      toast({ tone: 'info', title: 'Study pack permanently deleted' })
    },
    onError: (error) => {
      toast({ tone: 'error', title: 'Could not permanently delete study pack', body: errorMessage(error) })
    },
  })
  if (packs.isPending) return <Spinner label="Loading study packs…" />
  if (packs.isError)
    return (
      <LoadError
        error={packs.error}
        thing="Study packs"
        onRetry={() => packs.refetch()}
        back={{ to: '/lessons', label: 'Go to lessons' }}
      />
    )
  const totalPages = Math.max(1, packs.data.meta.total_pages)
  function renderCard(pack: PackSummary) {
    return (
            <li key={pack.id} className="group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-line bg-surface transition-shadow hover:shadow-md">
              <div className="flex flex-1 flex-col gap-4 p-5">
                <div className="flex items-start justify-between gap-2">
                  <div aria-hidden="true" className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-800">
                    <span className="flex h-5 w-5 items-stretch rounded-sm border border-current">
                      <span className="my-1 ml-1 flex-1 border-r border-current"></span>
                      <span className="m-1 flex-1 border-b border-t border-current"></span>
                    </span>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">{pack.aiGenerated ? 'AI generated' : 'Student created'}</span>
                </div>
                <div className="min-w-0">
                  {showArchived ? (
                    <p className="block break-words text-lg font-semibold text-slate-950">{pack.title}</p>
                  ) : (
                    <Link className={`block break-words text-lg font-semibold text-slate-950 hover:text-teal-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700`} to={`/packs/${pack.id}`}>
                      {pack.title}
                    </Link>
                  )}
                  {pack.sourceLabel && <p className="mt-1.5 break-words text-sm text-slate-600">{pack.sourceLabel}</p>}
                  <p className="mt-2 text-xs leading-5 text-slate-500">
                    Updated {dateFmt.format(new Date(pack.updatedAt))}
                  </p>
                </div>
                {!showArchived && (
                  <Link className={`${buttonClass('primary')} mt-auto self-start`} to={`/packs/${pack.id}`} aria-label={`Open ${pack.title}`}>
                    Open review <span aria-hidden="true">→</span>
                  </Link>
                )}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 px-5 py-3">
                {showArchived ? (
                  <>
                    <span className="text-xs font-medium text-slate-500">Archived</span>
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        variant="secondary"
                        className="!min-h-9 !px-3"
                        disabled={
                          (restore.isPending && restore.variables === pack.id) ||
                          (permanentDelete.isPending && permanentDelete.variables === pack.id)
                        }
                        aria-label={`Restore ${pack.title}`}
                        onClick={() =>
                          restore.mutate(pack.id, {
                            onSuccess: () => toast({ tone: 'success', title: 'Study pack restored', body: pack.title }),
                          })
                        }
                      >
                        {restore.isPending && restore.variables === pack.id ? 'Restoring…' : 'Restore'}
                      </Button>
                      <Button
                        variant="danger"
                        className="!min-h-9 !px-3 text-xs"
                        disabled={
                          (restore.isPending && restore.variables === pack.id) ||
                          (permanentDelete.isPending && permanentDelete.variables === pack.id)
                        }
                        aria-label={`Delete ${pack.title} permanently`}
                        onClick={async () => {
                          if (
                            await confirm({
                              title: 'Delete study pack permanently?',
                              body: 'This permanently removes the study pack and its questions. Past completed quiz scores stay in your history.',
                              confirmLabel: 'Delete permanently',
                              tone: 'danger',
                            })
                          ) {
                            permanentDelete.mutate(pack.id)
                          }
                        }}
                      >
                        {permanentDelete.isPending && permanentDelete.variables === pack.id ? 'Deleting…' : 'Delete permanently'}
                      </Button>
                    </div>
                  </>
                ) : (
                  <>
                    <Link
                      className={linkClass}
                      to={`/packs/${pack.id}/edit`}
                      aria-label={`Edit ${pack.title}`}
                    >
                      Edit
                    </Link>
                    <Button
                      variant="danger"
                      disabled={remove.isPending}
                      aria-label={`Archive ${pack.title}`}
                      onClick={async () => {
                        if (await confirm({ title: `Archive "${pack.title}"?`, body: 'It leaves your library. Saved attempts and results stay available.', confirmLabel: 'Archive pack', tone: 'danger' })) {
                          remove.mutate(pack.id, { onSuccess: () => toast({ tone: 'info', title: 'Study pack archived', body: pack.title }) })
                        }
                      }}
                    >
                      Archive
                    </Button>
                  </>
                )}
              </div>
            </li>
    )
  }
  return (
    <>
      {dialog}
      <PageHeader
        title="Study packs"
        actions={
          <Link className={buttonClass()} to="/lessons">
            Generate from a lesson
          </Link>
        }
      />
      <p className="mb-6 max-w-prose text-slate-600">
        Open your saved chapter reviews, practice their questions, or revise the material.
      </p>
      <div className="mb-4 inline-flex rounded-full border border-line bg-surface p-1" role="group" aria-label="Filter study packs by status">
        <button
          type="button"
          aria-pressed={!showArchived}
          onClick={() => update({ archived: '', page: '1' })}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
            !showArchived ? 'bg-brand text-on-brand shadow-xs' : 'text-slate-600 hover:text-ink'
          }`}
        >
          Active
        </button>
        <button
          type="button"
          aria-pressed={showArchived}
          onClick={() => update({ archived: 'true', page: '1' })}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
            showArchived ? 'bg-brand text-on-brand shadow-xs' : 'text-slate-600 hover:text-ink'
          }`}
        >
          Archived
        </button>
      </div>
      <form
        className="mb-6 flex flex-wrap items-end gap-3 rounded-2xl border border-line bg-surface p-4 sm:p-5"
        role="search"
        onSubmit={(event) => {
          event.preventDefault()
          update({ q: search.trim(), page: '1' })
        }}
      >
        <label className="min-w-[12rem] flex-1 text-sm font-medium">
          Search packs
          <input
            className={inputClass}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            type="search"
            placeholder="Search by chapter title"
            maxLength={100}
          />
        </label>
        <label className="min-w-[12rem] text-sm font-medium">
          Lesson
          <select
            className={inputClass}
            aria-label="Lesson"
            value={lessonId ?? ''}
            onChange={(event) => update({ lessonId: event.target.value, page: '1' })}
          >
            <option value="">All lessons</option>
            {lessons.data
              ?.filter((lesson) => lesson.packCount > 0 || lesson.id === lessonId)
              .map((lesson) => (
                <option key={lesson.id} value={lesson.id}>
                  {lesson.title} ({lesson.packCount})
                </option>
              ))}
          </select>
        </label>
        <label className="text-sm font-medium">
          Sort
          <select
            className={inputClass}
            value={sort}
            onChange={(event) => update({ sort: event.target.value, page: '1' })}
          >
            <option value="newest">Newest</option>
            <option value="oldest">Oldest</option>
          </select>
        </label>
        <Button type="submit" variant="secondary">
          Search
        </Button>
      </form>
      {remove.isError && (
        <p role="alert" className="mb-4 text-red-700">
          {errorMessage(remove.error)}
        </p>
      )}
      {packs.data.data.length === 0 ? (
        showArchived ? (
          <EmptyState title="No archived study packs.">
            <Button variant="secondary" onClick={() => update({ archived: '', page: '1' })}>
              View active study packs
            </Button>
          </EmptyState>
        ) : (
          <EmptyState title="No study packs on this page">
            <Link to="/lessons" className={linkClass}>
              Choose a lesson to generate a pack
            </Link>
          </EmptyState>
        )
      ) : (
        <div className="space-y-8" aria-busy={packs.isFetching}>
          {groupByLesson(packs.data.data).map(([id, items]) => {
            const lesson = lessonById.get(id)
            const heading = lesson?.title ?? 'Lesson'
            return (
              <section key={id} aria-labelledby={`lesson-${id}`}>
                <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
                  <h2 id={`lesson-${id}`} className="display-title text-2xl">{heading}</h2>
                  <p className="text-sm text-slate-600">
                    {lesson && `${lesson.packCount} study pack${lesson.packCount === 1 ? '' : 's'} · `}
                    {lessonId ? (
                      <Link className={linkClass} to={`/lessons/${id}`}>Open lesson</Link>
                    ) : (
                      <Link className={linkClass} to={`/packs?lessonId=${id}`}>Only this lesson</Link>
                    )}
                  </p>
                </div>
                <ul className="grid items-stretch gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {items.map(renderCard)}
                </ul>
              </section>
            )
          })}
        </div>
      )}
      <nav aria-label="Study pack pages" className="mt-4 flex items-center justify-between gap-3">
        <Button
          variant="secondary"
          disabled={page <= 1}
          onClick={() => update({ page: String(page - 1) })}
        >
          Previous
        </Button>
        <p className="text-sm">
          Page {page} of {totalPages}
        </p>
        <Button
          variant="secondary"
          disabled={page >= totalPages}
          onClick={() => update({ page: String(page + 1) })}
        >
          Next
        </Button>
      </nav>
    </>
  )
}

type PackSummary = components['schemas']['PackSummary']

/** Packs on this page in lesson groups, each group placed where its newest pack appears. */
function groupByLesson(packs: PackSummary[]): [string, PackSummary[]][] {
  const groups = new Map<string, PackSummary[]>()
  for (const pack of packs) groups.set(pack.lessonId, [...(groups.get(pack.lessonId) ?? []), pack])
  return [...groups]
}
