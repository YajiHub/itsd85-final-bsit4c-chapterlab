import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BackLink } from '../components/BackLink'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { DraftReadingPanel } from '../components/DraftReadingPanel'
import { KindIcon } from '../components/KindIcon'
import { ListenButton, TeacherLectureButton } from '../components/ListenButton'
import { LoadError } from '../components/LoadError'
import { MaterialAskPanel } from '../components/MaterialAskPanel'
import { MaterialDropzone, MaterialQueue, useMaterialQueue } from '../components/MaterialUploader'
import { MaterialViewer } from '../components/MaterialViewer'
import { SourceCredit } from '../components/SourceCredit'
import { SourceFinder, useFinderState } from '../components/SourceFinder'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { dismissBatch, generateAll, lessonKey, partsKey, refreshLibrary, stopBatch, useBatch, useGenerate, useLesson, useParts, usePendingGenerations, useStartedGenerations, type Lesson, type StudyPart } from '../lib/lessons'
import { QUESTION_FORMAT_OPTIONS, type SingleQuestionFormat } from '../lib/practice'
import { dateFmt } from '../lib/study'
import { markPartOpened, partProgressKey, togglePartDone, useStudyProgress, type PartProgress } from '../lib/studyProgress'
import { buttonClass, cardClass, formatChars, linkClass, plural } from '../lib/styles'
import { toast } from '../lib/toast'

export default function LessonDetail() {
  const { lessonId = '' } = useParams()
  const lesson = useLesson(lessonId)
  if (lesson.isPending) return <Spinner label="Loading lesson…" />
  if (lesson.isError)
    return <LoadError error={lesson.error} thing="Lesson" onRetry={() => lesson.refetch()} back={{ to: '/lessons', label: 'Back to lessons' }} />
  return <LessonView lesson={lesson.data} />
}

function LessonView({ lesson }: { lesson: Lesson }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const parts = useParts(lesson.id)
  const generate = useGenerate()
  const pending = usePendingGenerations().filter((v) => v.lessonId === lesson.id)
  const [dialog, confirm] = useConfirm()
  const [packToDelete, setPackToDelete] = useState<{ packId: string; label: string } | null>(null)
  const progressMap = useStudyProgress()
  const batch = useBatch(lesson.id)
  const [questionCount, setQuestionCount] = useState<5 | 10 | 15 | 20>(5)
  const [difficulty, setDifficulty] = useState<'mixed' | 'basic' | 'intermediate' | 'advanced'>('mixed')
  const [selectedFormats, setSelectedFormats] = useState<SingleQuestionFormat[]>(['multiple_choice'])
  const questionFormat = selectedFormats.length === 1 ? selectedFormats[0] : 'mixed'

  function toggleFormat(format: SingleQuestionFormat) {
    setSelectedFormats((prev) =>
      prev.includes(format) ? prev.filter((item) => item !== format) : [...prev, format]
    )
  }
  // ?read=<material id | notes>&section=<n>&q=<text> opens the reader at a passage (search, cite-back).
  const [params, setParams] = useSearchParams()
  const [viewing, setViewingState] = useState<{ id: string; section?: number; highlight?: string } | null>(() => {
    const read = params.get('read')
    return read ? { id: read, section: params.has('section') ? Number(params.get('section')) : undefined, highlight: params.get('q') ?? undefined } : null
  })
  const setViewing = (id: string | null) => {
    setViewingState(id ? { id } : null)
    if (!id && params.has('read')) setParams({}, { replace: true })
  }

  const refresh = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: lessonKey(lesson.id) }),
      queryClient.invalidateQueries({ queryKey: partsKey(lesson.id) }),
      queryClient.invalidateQueries({ queryKey: ['lessons'], exact: false }),
    ])
  const queue = useMaterialQueue({ lessonId: lesson.id, onUploaded: () => void refresh() })
  const [finder, setFinder] = useFinderState(lesson.title)

  const list = useMemo(() => parts.data?.parts ?? [], [parts.data])
  const done = list.filter((p) => p.packId).length
  const finishedCount = list.filter((p) => progressMap[partProgressKey(lesson.id, p.index, p.packId)]?.done).length
  // Match a pending request by label: a newly added chapter may have shifted the indexes.
  const busyPart =
    list.find((p) => p.generating)?.index ?? (pending[0] && (list.find((p) => p.label === pending[0].label)?.index ?? pending[0].part))
  const generating = busyPart !== undefined
  const next = list.find((p) => !p.packId)
  const remaining = list.filter((p) => !p.packId).length
  const batchActive = batch?.status === 'running' || batch?.status === 'stopping'
  const runAll = () => void generateAll(generate.mutateAsync, lesson, list, { questionCount, difficulty, questionFormat, questionFormats: selectedFormats })

  // A generation started before a refresh (or in another tab) has no request here to announce it.
  // Requests started in this tab toast on their own, so skip those labels.
  const startedHere = useStartedGenerations(lesson.id)
  const watched = useRef(new Map<string, boolean>())
  useEffect(() => {
    for (const part of list) {
      const was = watched.current.get(part.label)
      if (was && !part.generating && part.packId && !startedHere.has(part.label))
        toast({ tone: 'success', title: 'Study pack ready', body: part.label, action: { label: 'Open study pack', to: `/packs/${part.packId}` } })
      watched.current.set(part.label, part.generating)
    }
  }, [list, startedHere])

  function start(part: StudyPart) {
    generate.mutate({ lessonId: lesson.id, lessonTitle: lesson.title, part: part.index, label: part.label, questionCount, difficulty, questionFormat, questionFormats: selectedFormats })
  }

  const removeLesson = useMutation({
    mutationFn: async () => {
      const { error } = await api.DELETE('/api/v1/lessons/{lesson_id}', { params: { path: { lesson_id: lesson.id } } })
      if (error) throw error
    },
    onSuccess: async () => {
      await refreshLibrary(queryClient)
      toast({ tone: 'info', title: 'Lesson deleted', body: lesson.title })
      navigate('/lessons')
    },
    onError: (error) => toast({ tone: 'error', title: 'Could not delete the lesson', body: errorMessage(error) }),
  })

  const removeMaterial = useMutation({
    mutationFn: async (materialId: string) => {
      const { error } = await api.DELETE('/api/v1/lessons/{lesson_id}/materials/{material_id}', {
        params: { path: { lesson_id: lesson.id, material_id: materialId } },
      })
      if (error) throw error
    },
    onSuccess: () => refresh(),
    onError: (error) => toast({ tone: 'error', title: 'Could not remove the material', body: errorMessage(error) }),
  })

  const removePack = useMutation({
    mutationFn: async ({ packId, permanent }: { packId: string; label: string; permanent: boolean }) => {
      const { error } = await api.DELETE('/api/v1/packs/{pack_id}', {
        params: {
          path: { pack_id: packId },
          ...(permanent ? { query: { permanent: true } } : {}),
        },
      })
      if (error) throw error
    },
    onSuccess: async (_data, vars) => {
      setPackToDelete(null)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: lessonKey(lesson.id) }),
        queryClient.invalidateQueries({ queryKey: partsKey(lesson.id) }),
        queryClient.invalidateQueries({ queryKey: ['lesson', lesson.id] }),
        queryClient.invalidateQueries({ queryKey: ['lesson', lesson.id, 'parts'] }),
        queryClient.invalidateQueries({ queryKey: ['lessons'] }),
        queryClient.invalidateQueries({ queryKey: ['packs'] }),
      ])
      toast({
        tone: 'info',
        title: vars.permanent ? 'Study pack permanently deleted' : 'Study pack archived',
        body: vars.label,
      })
    },
    onError: (error, vars) =>
      toast({
        tone: 'error',
        title: vars.permanent ? 'Could not permanently delete study pack' : 'Could not archive study pack',
        body: errorMessage(error),
      }),
  })

  const markHeadings = useMutation({
    mutationFn: async (materialId: string) => {
      const { data, error } = await api.POST('/api/v1/lessons/{lesson_id}/materials/{material_id}/headings', {
        params: { path: { lesson_id: lesson.id, material_id: materialId } },
      })
      if (error || !data) throw error || new Error('The agent could not read this material.')
      return data.added
    },
    onSuccess: (added) => {
      refresh()
      toast(
        added
          ? { tone: 'success', title: `Marked ${plural(added, 'heading')}`, body: 'Study parts now end at these sections.' }
          : { tone: 'info', title: 'No headings found', body: 'Study parts stay split by page.' },
      )
    },
    onError: (error) => toast({ tone: 'error', title: 'Could not find headings', body: errorMessage(error) }),
  })

  async function askDeleteLesson() {
    if (await confirm({ title: `Delete "${lesson.title}"?`, body: 'Its materials and study packs leave your library. Past quiz results stay in your history.', confirmLabel: 'Delete lesson', tone: 'danger' }))
      removeLesson.mutate()
  }

  async function askRemoveMaterial(id: string, name: string) {
    if (await confirm({ title: `Remove "${name}"?`, body: 'Study packs already made from it keep working. Study parts are recalculated.', confirmLabel: 'Remove material', tone: 'danger' }))
      removeMaterial.mutate(id)
  }

  const empty = !lesson.materials.length && !lesson.notes.trim()
  const percent = list.length ? Math.round((done / list.length) * 100) : 0

  return (
    <>
      {dialog}
      {packToDelete && (
        <PackDeleteDialog
          label={packToDelete.label}
          pending={removePack.isPending}
          onCancel={() => setPackToDelete(null)}
          onArchive={() => removePack.mutate({ ...packToDelete, permanent: false })}
          onDeletePermanent={() => removePack.mutate({ ...packToDelete, permanent: true })}
        />
      )}
      {viewing && (
        <MaterialViewer
          lessonId={lesson.id}
          materialId={viewing.id}
          notes={lesson.notes}
          section={viewing.section}
          highlight={viewing.highlight}
          onClose={() => setViewing(null)}
        />
      )}
      <BackLink fallback={{ to: '/lessons', label: 'Lessons' }} className="mb-2" />
      <header className="mb-7 flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-5">
        <div className="min-w-0">
          <h1 className="display-title break-words text-4xl leading-tight text-slate-900 sm:text-[2.75rem]">{lesson.title}</h1>
          <p className="mt-2 text-sm text-slate-600">
            {plural(lesson.materialCount, 'material')} · {plural(list.length, 'study part')} ·{' '}
            {/* Regenerating a part keeps the earlier pack, so packs can outnumber parts: list them all. */}
            {lesson.packCount > 0 ? (
              <Link to={`/packs?lessonId=${lesson.id}`} className={linkClass}>{plural(lesson.packCount, 'study pack')}</Link>
            ) : (
              plural(lesson.packCount, 'study pack')
            )}{' '}
            ·{formatChars(lesson.charCount)} · updated{' '}
            <time dateTime={lesson.updatedAt}>{dateFmt.format(new Date(lesson.updatedAt))}</time>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {lesson.packCount > 0 && (
            <Link to={`/practice?lesson=${lesson.id}`} className={buttonClass('secondary')}>Take an exam</Link>
          )}
          <Link to={`/lessons/${lesson.id}/edit`} className={buttonClass('secondary')}>Edit title and notes</Link>
          <Button variant="danger" onClick={askDeleteLesson} disabled={removeLesson.isPending}>Delete</Button>
        </div>
      </header>

      {empty ? (
        <div className="space-y-6">
          <section className={`p-6 sm:p-8 ${cardClass}`}>
            <h2 className="text-lg font-semibold text-ink">Add your first reading</h2>
            <p className="mb-5 mt-1 text-sm text-slate-600">Drop the chapter PDF, slides exported as PDF, or Word handouts. No files? Find sources below. You can add more any time.</p>
            <MaterialDropzone onFiles={queue.addFiles} />
            <div className="mt-4"><MaterialQueue items={queue.items} onRemove={queue.remove} onRetry={queue.retry} /></div>
          </section>
          <DraftReadingPanel lessonId={lesson.id} defaultTopic={lesson.title} onCreated={() => void refresh()} />
          <SourceFinder lessonId={lesson.id} open state={finder} setState={setFinder} onAdded={refresh} />
        </div>
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(320px,380px)]">
          <div className="space-y-6">
            {/* Progress + the one obvious next step */}
            <section aria-labelledby="progress-heading" className="overflow-hidden rounded-2xl bg-panel p-6 text-white sm:p-7">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <h2 id="progress-heading" className="text-2xl font-semibold">{done} of {list.length} parts ready</h2>
                <p className="text-2xl font-semibold tabular-nums text-paper/85">{percent}%</p>
              </div>
              <div className="mt-4 h-2 overflow-hidden rounded-full bg-paper/15" role="progressbar" aria-label="Parts with a study pack" aria-valuemin={0} aria-valuemax={list.length} aria-valuenow={done}>
                <div className="h-full rounded-full bg-accent transition-[width] duration-500" style={{ width: `${percent}%` }} />
              </div>
              <div className="mt-4 flex flex-wrap gap-3">
                <label className="text-sm">Questions per pack
                  <select className="ml-2 rounded-lg bg-white px-2 py-1 text-slate-900" value={questionCount} disabled={generating || batchActive} onChange={(e) => setQuestionCount(Number(e.target.value) as typeof questionCount)}>
                    {[5, 10, 15, 20].map((count) => <option key={count}>{count}</option>)}
                  </select>
                </label>
                <label className="text-sm">Difficulty
                  <select className="ml-2 rounded-lg bg-white px-2 py-1 text-slate-900" value={difficulty} disabled={generating || batchActive} onChange={(e) => setDifficulty(e.target.value as typeof difficulty)}>
                    <option value="mixed">Mixed</option><option value="basic">Basic</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option>
                  </select>
                </label>
              </div>
              <fieldset className="mt-4" disabled={generating || batchActive}>
                <legend className="mb-2 text-sm font-semibold text-white">Question formats</legend>
                <div className="flex flex-wrap gap-2">
                  {QUESTION_FORMAT_OPTIONS.map((opt) => {
                    const checked = selectedFormats.includes(opt.value)
                    return (
                      <label
                        key={opt.value}
                        className={`inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-sm transition-colors ${
                          checked ? 'border-accent bg-accent font-semibold text-on-accent' : 'border-paper/30 bg-paper/10 text-paper hover:bg-paper/20'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleFormat(opt.value)}
                          className="size-4 accent-[var(--color-brand)]"
                        />
                        <span>{opt.label}</span>
                      </label>
                    )
                  })}
                </div>
                <p className={`mt-2 text-xs ${selectedFormats.length === 0 ? 'font-medium text-amber-200' : 'text-paper/80'}`}>
                  {selectedFormats.length === 0
                    ? 'Choose at least one question format.'
                    : 'Tick one format, or tick several to build a custom mixed pack.'}
                </p>
              </fieldset>
              <div className="mt-5" aria-live="polite">
                {batchActive ? (
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <p className="font-semibold">
                        Generating all parts: {batch.done} of {batch.total} done{batch.current ? `, working on part ${batch.current}` : ''}
                      </p>
                      <button
                        type="button"
                        onClick={() => stopBatch(lesson.id)}
                        disabled={batch.status === 'stopping'}
                        className="min-h-10 rounded-lg border border-paper/40 px-3 text-sm font-semibold text-white hover:bg-paper/10 disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
                      >
                        {batch.status === 'stopping' ? 'Stopping after this part…' : 'Stop after this part'}
                      </button>
                    </div>
                    <p className="mt-1 text-sm text-paper/80">Keeps going while you study elsewhere. Pauses by itself at the hourly limit.</p>
                    <div className="progress-indeterminate mt-3 h-1.5 rounded-full bg-paper/15" aria-hidden="true" />
                  </div>
                ) : generating ? (
                  <div>
                    <p className="font-semibold">Generating part {busyPart}…</p>
                    <p className="mt-1 text-sm text-paper/80">Usually under a minute. You can keep studying elsewhere; a message appears when it is ready.</p>
                    <div className="progress-indeterminate mt-3 h-1.5 rounded-full bg-paper/15" aria-hidden="true" />
                  </div>
                ) : next ? (
                  <div className="flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      disabled={selectedFormats.length === 0}
                      onClick={() => start(next)}
                      className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-accent px-5 py-2.5 text-sm font-semibold text-on-accent transition-[filter] hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
                    >
                      {done ? 'Generate next part' : 'Generate first study pack'} →
                    </button>
                    {remaining > 1 && (
                      <button
                        type="button"
                        disabled={selectedFormats.length === 0}
                        onClick={runAll}
                        className="inline-flex min-h-11 items-center rounded-lg border border-paper/50 bg-paper/10 px-4 text-sm font-semibold text-white hover:bg-paper/20 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
                      >
                        {batch?.status === 'paused' ? 'Resume' : 'Generate all'} {remaining} parts
                      </button>
                    )}
                    <span className="min-w-0 basis-full text-sm text-paper/80">Next: part {next.index}, {next.label}</span>
                    {batch?.message && (batch.status === 'paused' || batch.status === 'failed') && (
                      <p className="flex basis-full items-start justify-between gap-3 rounded-lg bg-paper/10 p-3 text-sm text-paper/90">
                        <span>{batch.message}</span>
                        <button type="button" onClick={() => dismissBatch(lesson.id)} className="shrink-0 font-semibold underline underline-offset-2">Dismiss</button>
                      </p>
                    )}
                  </div>
                ) : list.length ? (
                  <p className="text-sm text-paper/90">Every part has a study pack. Practise them below, or regenerate a part for fresh questions.</p>
                ) : (
                  <Spinner label="Working out study parts…" />
                )}
              </div>
            </section>

            <section aria-labelledby="parts-heading" className={`p-5 sm:p-6 ${cardClass}`}>
              <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h2 id="parts-heading" className="text-lg font-semibold text-ink">Study parts</h2>
                  {list.length > 0 && (
                    <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800">
                      {finishedCount} of {list.length} finished
                    </span>
                  )}
                </div>
                {parts.data && <p className="text-xs text-slate-600">Each part is about {formatChars(parts.data.budget)}, cut at page and section edges</p>}
              </div>
              <p className="mb-4 text-sm text-slate-600">Practise one part at a time. Every question links back to the exact passage.</p>
              {parts.isError ? (
                <p role="alert" className="text-sm text-red-700">{errorMessage(parts.error, 'Could not load study parts.')}</p>
              ) : (
                <ol className="divide-y divide-slate-200">
                  {list.map((part) => {
                    const pKey = partProgressKey(lesson.id, part.index, part.packId)
                    return (
                      <PartRow
                        key={part.index}
                        lessonId={lesson.id}
                        notes={lesson.notes}
                        part={part}
                        progressKey={pKey}
                        progress={progressMap[pKey]}
                        busy={generating}
                        isBusy={busyPart === part.index}
                        deletingPack={removePack.isPending && removePack.variables?.packId === part.packId}
                        onGenerate={() => start(part)}
                        onToggleDone={() => togglePartDone(pKey)}
                        onMarkOpened={() => markPartOpened(pKey)}
                        onDeletePack={(packId, label) => setPackToDelete({ packId, label })}
                      />
                    )
                  })}
                </ol>
              )}
            </section>

            <MaterialAskPanel lessonId={lesson.id} materials={lesson.materials ?? []} />
          </div>

          <aside className="space-y-6">
            <section aria-labelledby="materials-heading" className={`p-5 sm:p-6 ${cardClass}`}>
              <h2 id="materials-heading" className="text-lg font-semibold text-ink">Materials</h2>
              <ul className="mt-2 divide-y divide-line">
                {lesson.materials.map((m) => (
                  <li key={m.id} className="py-3">
                    <div className="flex items-start gap-3">
                      <KindIcon kind={m.kind} />
                      <div className="min-w-0 flex-1">
                        <p className="break-words text-sm font-medium text-ink">{m.name}</p>
                        <p className="mt-0.5 text-xs text-slate-600">
                          {m.source && <span className="mr-1.5 rounded-full bg-teal-50 px-2 py-0.5 font-semibold text-teal-800">Imported source</span>}
                          {plural(m.sectionCount, m.kind === 'pdf' ? 'page' : 'section')} · {formatChars(m.charCount)}
                        </p>
                        {m.source && <SourceCredit source={m.source} className="mt-1" />}
                      </div>
                    </div>
                    <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                      <Button variant="ghost" className="!min-h-9 !px-2.5 text-xs" onClick={() => setViewing(m.id)} aria-label={`Read ${m.name}`}>Read</Button>
                      <TeacherLectureButton
                        title={m.name}
                        lessonId={lesson.id}
                        materialId={m.id}
                        compact
                      />
                      {!m.source && (
                        <Button
                          variant="ghost"
                          className="!min-h-9 !px-2.5 text-xs"
                          disabled={markHeadings.isPending}
                          onClick={() => markHeadings.mutate(m.id)}
                          aria-label={`Find headings in ${m.name}`}
                          title="Ask the agent which lines are section headings so study parts follow them"
                        >
                          {markHeadings.isPending && markHeadings.variables === m.id ? 'Finding…' : 'Find headings'}
                        </Button>
                      )}
                      <Button variant="ghost" className="!min-h-9 !px-2.5 text-xs text-red-700 hover:!bg-red-50" onClick={() => askRemoveMaterial(m.id, m.name)} aria-label={`Remove ${m.name}`}>Remove</Button>
                    </div>
                  </li>
                ))}
                {lesson.notes.trim() && (
                  <li className="py-3">
                    <div className="flex items-center gap-3">
                      <KindIcon kind="notes" />
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-semibold text-ink">Your notes</p>
                        <p className="text-xs text-slate-600">{formatChars(lesson.notes.length)}</p>
                      </div>
                    </div>
                    <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                      <Button variant="ghost" className="!min-h-9 !px-2.5 text-xs" onClick={() => setViewing('notes')} aria-label="Read your notes">Read</Button>
                      <ListenButton title={`${lesson.title} — Notes`} text={lesson.notes} compact />
                      <TeacherLectureButton title={`${lesson.title} — Notes`} lessonId={lesson.id} compact />
                      <Link to={`/lessons/${lesson.id}/edit`} className={buttonClass('ghost', '!min-h-9 !px-2.5 text-xs')}>Edit</Link>
                    </div>
                  </li>
                )}
              </ul>
              <div className="mt-4 space-y-3">
                <MaterialDropzone onFiles={queue.addFiles} compact />
                <MaterialQueue items={queue.items} onRemove={queue.remove} onRetry={queue.retry} />
              </div>
            </section>
            <DraftReadingPanel lessonId={lesson.id} defaultTopic={lesson.title} onCreated={() => void refresh()} />
            <SourceFinder lessonId={lesson.id} open={finder.query !== null} state={finder} setState={setFinder} onAdded={refresh} />
          </aside>
        </div>
      )}
    </>
  )
}

function PackDeleteDialog({
  label,
  pending,
  onCancel,
  onArchive,
  onDeletePermanent,
}: {
  label: string
  pending: boolean
  onCancel: () => void
  onArchive: () => void
  onDeletePermanent: () => void
}) {
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const el = dialogRef.current
    if (el && !el.open) el.showModal()
    return () => {
      if (el?.open) el.close()
    }
  }, [])

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="delete-pack-title"
      onCancel={(event) => {
        event.preventDefault()
        if (!pending) onCancel()
      }}
      className="m-auto w-[min(30rem,calc(100vw-2rem))] rounded-2xl border border-line bg-surface p-0 text-ink shadow-2xl"
    >
      <div className="p-6">
        <h2 id="delete-pack-title" className="text-lg font-semibold text-ink">
          Remove study pack for &ldquo;{label}&rdquo;?
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-600">
          Archive moves the pack out of your active library so you can restore it later. Delete permanently removes the pack and its questions immediately. Past completed quiz scores stay in your history.
        </p>
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button variant="secondary" autoFocus disabled={pending} onClick={onCancel}>
            Cancel
          </Button>
          <Button variant="secondary" disabled={pending} onClick={onArchive}>
            Archive
          </Button>
          <Button variant="dangerSolid" disabled={pending} onClick={onDeletePermanent}>
            Delete permanently
          </Button>
        </div>
      </div>
    </dialog>
  )
}

function PartRow({
  lessonId,
  notes,
  part,
  progressKey,
  progress,
  busy,
  isBusy,
  deletingPack,
  onGenerate,
  onToggleDone,
  onMarkOpened,
  onDeletePack,
}: {
  lessonId: string
  notes: string
  part: StudyPart
  progressKey: string
  progress?: PartProgress
  busy: boolean
  isBusy: boolean
  deletingPack: boolean
  onGenerate: () => void
  onToggleDone: () => void
  onMarkOpened: () => void
  onDeletePack: (packId: string, label: string) => void
}) {
  const isNotesPart = !part.materialId && notes.trim().length > 0
  const isDone = Boolean(progress?.done)
  const isListened = Boolean(progress?.listened)
  const isOpened = Boolean(progress?.opened)

  return (
    <li className="flex flex-col gap-2.5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <button
          type="button"
          onClick={onToggleDone}
          aria-pressed={isDone}
          title={isDone ? 'Mark as not finished' : 'Mark as finished'}
          aria-label={isDone ? `Mark part ${part.index} as not finished` : `Mark part ${part.index} as finished`}
          className={`grid size-9 shrink-0 cursor-pointer place-items-center rounded-full text-sm font-semibold tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
            isDone
              ? 'bg-teal-600 text-white hover:bg-teal-700'
              : part.packId
                ? 'border border-teal-300 bg-teal-50 text-teal-800 hover:border-teal-500 hover:bg-teal-100'
                : 'border border-slate-200 bg-slate-100 text-slate-700 hover:border-slate-400 hover:bg-slate-200'
          }`}
        >
          {isDone ? <span aria-hidden="true">✓</span> : part.index}
        </button>
        <div className="min-w-0 flex-1">
          <p className="break-words text-sm font-semibold text-ink">
            <span className="sr-only">Part {part.index}: </span>
            {part.label}
          </p>
          <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-slate-600">
            <span>
              {formatChars(part.charCount)} · {isBusy ? 'Generating…' : part.packId ? 'Study pack ready' : 'Not generated yet'}
            </span>
            {isDone && (
              <span className="rounded-full bg-teal-50 px-2 py-0.5 font-semibold text-teal-800">Finished</span>
            )}
            {isListened && (
              <span className="rounded-full bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-800">Listened</span>
            )}
            {isOpened && !isDone && (
              <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">Opened</span>
            )}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 pl-12 sm:shrink-0 sm:pl-0">
        <ListenButton
          title={part.label}
          text={isNotesPart ? notes : undefined}
          lessonId={lessonId}
          materialId={part.materialId ?? undefined}
          packId={part.packId ?? undefined}
          progressKey={progressKey}
          compact
        />
        <TeacherLectureButton
          title={part.label}
          lessonId={lessonId}
          materialId={part.materialId ?? undefined}
          packId={part.packId ?? undefined}
          progressKey={progressKey}
          compact
        />
        {isBusy ? (
          <span className="inline-flex items-center gap-2 text-sm text-slate-600"><span className="size-4 animate-spin rounded-full border-2 border-slate-300 border-t-brand" aria-hidden="true" />Working</span>
        ) : part.packId ? (
          <>
            <Link to={`/packs/${part.packId}`} onClick={onMarkOpened} className={buttonClass('primary', '!min-h-9 !px-3')}>Study</Link>
            <Button variant="ghost" className="!min-h-9 !px-3" disabled={busy} onClick={onGenerate} aria-label={`Regenerate part ${part.index}`}>Regenerate</Button>
            <Link to={`/packs/${part.packId}/edit`} className={buttonClass('ghost', '!min-h-9 !px-2.5 text-xs')} aria-label={`Edit pack for part ${part.index}`}>Edit</Link>
            <Button
              variant="ghost"
              className="!min-h-9 !px-2.5 text-xs text-red-700 hover:!bg-red-50"
              disabled={deletingPack}
              onClick={() => onDeletePack(part.packId!, part.label)}
              aria-label={`Delete pack for part ${part.index}`}
            >
              {deletingPack ? 'Deleting…' : 'Delete'}
            </Button>
          </>
        ) : (
          <Button variant="secondary" className="!min-h-9 !px-3" disabled={busy} onClick={onGenerate} aria-label={`Generate study pack for part ${part.index}`}>Generate</Button>
        )}
      </div>
    </li>
  )
}
