import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { EmptyState } from '../components/EmptyState'
import { useConfirm } from '../components/ConfirmDialog'
import { StudyIcon } from '../components/StudyIcon'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { buttonClass, formatChars, inputClass } from '../lib/styles'
import { toast } from '../lib/toast'

type Sort = 'newest' | 'oldest'

const dateFmt = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export default function Lessons() {
  const [params, setParams] = useSearchParams()
  const page = Math.max(1, Number(params.get('page')) || 1)
  const q = params.get('q') ?? ''
  const sort: Sort = params.get('sort') === 'oldest' ? 'oldest' : 'newest'
  const showArchived = params.get('archived') === 'true'

  function update(next: { page?: number; q?: string; sort?: Sort; archived?: boolean }) {
    const merged = { page, q, sort, archived: showArchived, ...next }
    const out = new URLSearchParams()
    if (merged.page > 1) out.set('page', String(merged.page))
    if (merged.q) out.set('q', merged.q)
    if (merged.sort !== 'newest') out.set('sort', merged.sort)
    if (merged.archived) out.set('archived', 'true')
    setParams(out)
  }

  // Search box: local text, pushed to the URL after 300ms idle (or on Enter).
  const [search, setSearch] = useState(q)
  const [syncedQ, setSyncedQ] = useState(q)
  if (syncedQ !== q) {
    // URL changed under us (back/forward, clear search): follow it.
    setSyncedQ(q)
    setSearch(q)
  }
  useEffect(() => {
    const next = search.trim()
    if (next === q) return
    const t = setTimeout(
      () =>
        setParams((prev) => {
          const out = new URLSearchParams(prev)
          out.delete('page')
          if (next) out.set('q', next)
          else out.delete('q')
          return out
        }),
      300,
    )
    return () => clearTimeout(t)
  }, [search, q, setParams])

  const queryClient = useQueryClient()
  const lessons = useQuery({
    queryKey: ['lessons', { page, q, sort, archived: showArchived }],
    placeholderData: keepPreviousData,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/lessons', {
        params: { query: { page, sort, q: q || undefined, archived: showArchived } },
      })
      if (error || !data) throw error ?? new Error('Could not load lessons.')
      return data
    },
  })

  const remove = useMutation({
    mutationFn: async (lessonId: string) => {
      const { error } = await api.DELETE('/api/v1/lessons/{lesson_id}', {
        params: { path: { lesson_id: lessonId } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      // Deleting the last row of a later page: step back so the user is not left on an empty page.
      if (lessons.data?.data.length === 1 && page > 1) update({ page: page - 1 })
      return queryClient.invalidateQueries({ queryKey: ['lessons'] })
    },
  })

  const restore = useMutation({
    mutationFn: async (lessonId: string) => {
      const { error } = await api.POST('/api/v1/lessons/{lesson_id}/restore', {
        params: { path: { lesson_id: lessonId } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      if (lessons.data?.data.length === 1 && page > 1) update({ page: page - 1 })
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['lessons'] }),
        queryClient.invalidateQueries({ queryKey: ['packs'] }),
      ])
    },
    onError: (error) => {
      toast({ tone: 'error', title: 'Could not restore lesson', body: errorMessage(error, 'Try again in a moment.') })
    },
  })

  const permanentDelete = useMutation({
    mutationFn: async (id: string) => {
      const { error } = await api.DELETE('/api/v1/lessons/{lesson_id}', {
        params: { path: { lesson_id: id }, query: { permanent: true } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      if (lessons.data?.data.length === 1 && page > 1) update({ page: page - 1 })
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['lessons'] }),
        queryClient.invalidateQueries({ queryKey: ['packs'] }),
      ])
      toast({ tone: 'info', title: 'Lesson permanently deleted' })
    },
    onError: (error) => {
      toast({ tone: 'error', title: 'Could not permanently delete lesson', body: errorMessage(error, 'Try again in a moment.') })
    },
  })

  const [dialog, confirm] = useConfirm()
  async function confirmDelete(id: string, title: string) {
    const ok = await confirm({
      title: `Delete "${title}"?`,
      body: 'Its materials and study packs leave your library. Past quiz results stay in your history.',
      confirmLabel: 'Delete lesson',
      tone: 'danger',
    })
    if (ok) remove.mutate(id, { onSuccess: () => toast({ tone: 'info', title: 'Lesson deleted', body: title }) })
  }

  async function confirmPermanentDelete(id: string) {
    const ok = await confirm({
      title: 'Delete lesson permanently?',
      body: 'This permanently removes the lesson, its uploaded materials, and its study packs. Past completed quiz scores stay in your history.',
      confirmLabel: 'Delete permanently',
      tone: 'danger',
    })
    if (ok) permanentDelete.mutate(id)
  }

  const newButton = (
    <Link to="/lessons/new" className={buttonClass('primary')}>
      New lesson
    </Link>
  )

  const data = lessons.data
  const totalPages = data ? Math.max(1, data.meta.total_pages) : 1

  return (
    <>
      {dialog}
      <PageHeader title="Lessons" actions={newButton} />
      <p className="mb-6 max-w-2xl text-sm leading-relaxed text-slate-600">One lesson per chapter or topic. Open a lesson to add readings, see its study parts and generate practice packs.</p>

      <div className="mb-4 inline-flex rounded-full border border-line bg-surface p-1" role="group" aria-label="Filter lessons by status">
        <button
          type="button"
          aria-pressed={!showArchived}
          onClick={() => update({ archived: false, page: 1 })}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
            !showArchived ? 'bg-brand text-on-brand shadow-xs' : 'text-slate-600 hover:text-ink'
          }`}
        >
          Active
        </button>
        <button
          type="button"
          aria-pressed={showArchived}
          onClick={() => update({ archived: true, page: 1 })}
          className={`rounded-full px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
            showArchived ? 'bg-brand text-on-brand shadow-xs' : 'text-slate-600 hover:text-ink'
          }`}
        >
          Archived
        </button>
      </div>

      <form
        role="search"
        className="mb-6 flex flex-col gap-3 rounded-xl border border-line bg-surface p-4 sm:flex-row sm:items-end"
        onSubmit={(e) => {
          e.preventDefault()
          update({ q: search.trim(), page: 1 })
        }}
      >
        <div className="flex-1 space-y-1">
          <label htmlFor="lesson-search" className="block text-sm font-medium text-slate-800">
            Search lessons
          </label>
          <input
            id="lesson-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by title"
            className={inputClass}
          />
        </div>
        <div className="space-y-1">
          <label htmlFor="lesson-sort" className="block text-sm font-medium text-slate-800">
            Sort
          </label>
          <select
            id="lesson-sort"
            value={sort}
            onChange={(e) => update({ sort: e.target.value as Sort, page: 1 })}
            className={inputClass}
          >
            <option value="newest">Newest</option>
            <option value="oldest">Oldest</option>
          </select>
        </div>
      </form>

      {remove.isError && (
        <p role="alert" className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-800">
          {errorMessage(remove.error, 'Could not delete the lesson.')}
        </p>
      )}

      {lessons.isPending ? (
        <Spinner label="Loading lessons…" />
      ) : lessons.isError ? (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-6 text-red-800">
          <p>{errorMessage(lessons.error, 'Could not load lessons.')}</p>
          <Button variant="secondary" className="mt-3" onClick={() => lessons.refetch()}>
            Try again
          </Button>
        </div>
      ) : data!.data.length === 0 ? (
        q ? (
          <EmptyState title={`No ${showArchived ? 'archived ' : ''}lessons match "${q}".`}>
            <Button variant="secondary" onClick={() => update({ q: '', page: 1 })}>
              Clear search
            </Button>
          </EmptyState>
        ) : page > 1 ? (
          <EmptyState title="This page is empty.">
            <Button variant="secondary" onClick={() => update({ page: 1 })}>
              Go to page 1
            </Button>
          </EmptyState>
        ) : showArchived ? (
          <EmptyState title="No archived lessons.">
            <Button variant="secondary" onClick={() => update({ archived: false, page: 1 })}>
              View active lessons
            </Button>
          </EmptyState>
        ) : (
          <EmptyState title="No lessons yet">{newButton}</EmptyState>
        )
      ) : (
        <>
          <div className="mb-3 flex items-center justify-between gap-3 text-sm">
            <h2 className="font-semibold text-ink">{showArchived ? 'Archived lessons' : 'Your lessons'}</h2>
            <span className="text-slate-600">{data!.meta.total} {data!.meta.total === 1 ? 'lesson' : 'lessons'}</span>
          </div>
          <ul className="grid gap-4 md:grid-cols-2" aria-busy={lessons.isFetching}>
            {data!.data.map((lesson) => (
              <li key={lesson.id} className="group relative flex min-w-0 flex-col gap-4 rounded-2xl border border-line bg-surface p-5 transition-[border-color,box-shadow] hover:border-indigo-500 hover:shadow-md focus-within:border-indigo-500 sm:p-6">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-indigo-50 text-indigo-600" aria-hidden="true">
                    <StudyIcon name="lesson" className="size-6" />
                  </span>
                  <div className="min-w-0 flex-1">
                    {showArchived ? (
                      <p className="break-words text-base font-semibold text-ink">{lesson.title}</p>
                    ) : (
                      /* The title link covers the whole card (after:inset-0) so the card is one big target. */
                      <Link
                        to={`/lessons/${lesson.id}`}
                        className="break-words text-base font-semibold text-ink after:absolute after:inset-0 after:rounded-2xl focus-visible:outline-none group-hover:text-indigo-700"
                      >
                        {lesson.title}
                      </Link>
                    )}
                    <p className="mt-1 text-xs text-slate-600">
                      Updated <time dateTime={lesson.updatedAt}>{dateFmt.format(new Date(lesson.updatedAt))}</time>
                    </p>
                  </div>
                  {!showArchived && lesson.generating && (
                    <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">
                      <span className="size-2 animate-pulse rounded-full bg-brand" aria-hidden="true" /> Generating
                    </span>
                  )}
                </div>
                <dl className="grid grid-cols-3 gap-2 text-center">
                  <Stat label="Materials" value={lesson.materialCount} />
                  <Stat label="Study packs" value={lesson.packCount} />
                  <Stat label="Size" value={lesson.charCount ? formatChars(lesson.charCount).replace(' characters', '') : '0'} />
                </dl>
                <div className="relative z-10 mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4">
                  {showArchived ? (
                    <>
                      <span className="text-xs font-medium text-slate-500">Archived</span>
                      <div className="flex flex-wrap items-center gap-2">
                        <Button
                          variant="secondary"
                          className="!min-h-9 !px-3"
                          onClick={() =>
                            restore.mutate(lesson.id, {
                              onSuccess: () => toast({ tone: 'success', title: 'Lesson restored', body: lesson.title }),
                            })
                          }
                          disabled={
                            (restore.isPending && restore.variables === lesson.id) ||
                            (permanentDelete.isPending && permanentDelete.variables === lesson.id)
                          }
                          aria-label={`Restore ${lesson.title}`}
                        >
                          {restore.isPending && restore.variables === lesson.id ? 'Restoring…' : 'Restore'}
                        </Button>
                        <Button
                          variant="danger"
                          className="!min-h-9 !px-3 text-xs"
                          onClick={() => confirmPermanentDelete(lesson.id)}
                          disabled={
                            (restore.isPending && restore.variables === lesson.id) ||
                            (permanentDelete.isPending && permanentDelete.variables === lesson.id)
                          }
                          aria-label={`Delete ${lesson.title} permanently`}
                        >
                          {permanentDelete.isPending && permanentDelete.variables === lesson.id ? 'Deleting…' : 'Delete permanently'}
                        </Button>
                      </div>
                    </>
                  ) : (
                    <>
                      <span className="text-sm font-semibold text-indigo-700" aria-hidden="true">
                        Open lesson →
                      </span>
                      <Button
                        variant="ghost"
                        className="!min-h-9 !px-3 text-red-700 hover:!bg-red-50"
                        onClick={() => confirmDelete(lesson.id, lesson.title)}
                        disabled={remove.isPending && remove.variables === lesson.id}
                        aria-label={`Delete ${lesson.title}`}
                      >
                        Delete
                      </Button>
                    </>
                  )}
                </div>
              </li>
            ))}
          </ul>
          <nav aria-label="Pagination" className="mt-4 flex items-center justify-between gap-3">
            <Button variant="secondary" disabled={page <= 1} onClick={() => update({ page: page - 1 })}>
              Previous
            </Button>
            <p role="status" className="text-sm text-slate-600">
              Page {page} of {totalPages}
            </p>
            <Button variant="secondary" disabled={page >= totalPages} onClick={() => update({ page: page + 1 })}>
              Next
            </Button>
          </nav>
        </>
      )}
    </>
  )
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-lg bg-slate-50 px-2 py-2">
      <dt className="text-[0.7rem] font-medium text-slate-600">{label}</dt>
      <dd className="mt-0.5 text-base font-semibold tabular-nums text-ink">{value}</dd>
    </div>
  )
}
