import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, apiError } from '../api/client'
import type { components } from '../api/schema'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { MindMap } from '../components/MindMap'
import { ReadingLink } from '../components/ReadingLink'
import { SectionTable } from '../components/SectionTable'
import { SourcePassage } from '../components/SourcePassage'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import {
  attemptKey,
  dateFmt,
  isWorked,
  KIND_LABEL,
  LETTERS,
  WORKED_NOTE,
  useAttempt,
  usePack,
  type AttemptItem,
  type Pack,
} from '../lib/study'
import { reviewKey } from '../lib/practice'
import { buttonClass, inputClass, linkClass } from '../lib/styles'
import { toast } from '../lib/toast'
import { SourceCredit } from '../components/SourceCredit'

export default function Workspace() {
  const { packId, attemptId } = useParams()
  return attemptId ? <Practice attemptId={attemptId} /> : <Review packId={packId ?? ''} />
}

function Review({ packId }: { packId: string }) {
  const pack = usePack(packId)
  if (pack.isPending) return <Spinner label="Loading study pack…" />
  if (pack.isError)
    return (
      <LoadError
        error={pack.error}
        thing="Study pack"
        onRetry={() => pack.refetch()}
        back={{ to: '/packs', label: 'Back to packs' }}
      />
    )
  return <StudyPack key={packId} pack={pack.data} />
}

function StudyPack({ pack }: { pack: Pack }) {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') || 'review'
  const page = Math.max(1, Number(params.get('page')) || 1)
  const start = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/attempts', { body: { packId: pack.id } })
      if (error || !data) throw error ?? new Error('Could not start practice.')
      return data
    },
    onSuccess: (attempt) => navigate(`/practice/${attempt.id}`),
  })
  const attempts = useQuery({
    queryKey: ['attempts', 'pack-history', pack.id],
    enabled: tab === 'revisit',
    queryFn: async ({ signal }) => {
      const { data, error } = await api.GET('/api/v1/attempts', {
        params: { query: { page: 1, limit: 100, sort: 'newest' } },
        signal,
      })
      if (error || !data) throw error ?? new Error('Could not load practice history.')
      const items = [...data.data]
      // ponytail: read all summary pages for this pilot; add an API pack filter for large histories.
      for (let next = 2; next <= data.meta.total_pages; next++) {
        const result = await api.GET('/api/v1/attempts', {
          params: { query: { page: next, limit: 100, sort: 'newest' } },
          signal,
        })
        if (result.error || !result.data)
          throw result.error ?? new Error('Could not load practice history.')
        items.push(...result.data.data)
      }
      const packItems = items.filter((item) => item.packId === pack.id)
      return { items: packItems, total: packItems.length, pageSize: data.meta.limit }
    },
  })
  return (
    <>
      <Link to="/packs" className={`${linkClass} mb-4 inline-flex items-center gap-2 text-sm`}>
        <span aria-hidden="true">←</span> Study packs
      </Link>
      <PageHeader
        title={pack.title}
        actions={
          <Link className={buttonClass('secondary')} to={`/packs/${pack.id}/edit`}>
            Edit pack
          </Link>
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-slate-600">
        <span className="rounded-full bg-teal-100 px-3 py-1 font-medium text-teal-900">{pack.aiGenerated ? 'AI generated' : 'Study material'}</span>
        {pack.sourceLabel && <span className="font-medium text-ink">{pack.sourceLabel}</span>}
        <Link to={`/lessons/${pack.lessonId}`} className={linkClass}>Open lesson</Link>
        <span>{pack.guide.length} concepts</span>
        <span>{pack.questions.length} questions</span>
        <span>{pack.sourceParagraphs.length} source passages</span>
      </div>
      {pack.source && <SourceCredit source={pack.source} className="-mt-3 mb-6 max-w-3xl" />}
      <nav aria-label="Study sections" className="mb-8 grid grid-cols-4 gap-1 rounded-xl border border-slate-200 bg-white p-1.5 sm:max-w-xl">
        {['review', 'map', 'practice', 'revisit'].map((name) => (
          <Button
            key={name}
            variant={tab === name ? 'primary' : 'secondary'}
            className={tab === name ? 'shadow-sm' : '!border-transparent !bg-transparent'}
            aria-current={tab === name ? 'page' : undefined}
            onClick={() => setParams({ tab: name })}
          >
            {name[0].toUpperCase() + name.slice(1)}
          </Button>
        ))}
      </nav>
      {tab === 'review' && (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_19rem]">
          <div className="min-w-0 space-y-6">
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <div className="border-b border-slate-200 px-5 py-5 sm:px-7 sm:py-6">
              <h2 className="text-xl font-semibold">Concept guide</h2>
              <p className="mt-1 text-sm text-slate-600">The essential ideas from your material</p>
            </div>
            <div className="divide-y divide-slate-200 px-5 sm:px-7">
            {pack.guide.map((concept, index) => (
              <div key={index} className="grid grid-cols-[2.25rem_minmax(0,1fr)] gap-3 py-5">
                <div className="flex size-9 items-center justify-center rounded-lg bg-teal-50 text-sm font-semibold tabular-nums text-teal-800" aria-hidden="true">{String(index + 1).padStart(2, '0')}</div>
                <div className="min-w-0">
                <h3 className="font-semibold text-slate-900">{concept.label}</h3>
                <p className="mt-2 whitespace-pre-wrap break-words leading-7 text-slate-700">
                  {concept.description}
                </p>
                </div>
              </div>
            ))}
            </div>
          </section>
          {pack.sections?.map((section, index) => <SectionTable key={index} section={section} />)}
          {!pack.sections && !!pack.comparison?.length && (
            <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
              <h2 className="border-b border-slate-200 px-5 py-5 text-xl font-semibold sm:px-7">Compare concepts</h2>
              <dl className="divide-y divide-slate-200 px-5 sm:px-7">
                {pack.comparison.map((concept, index) => (
                  <div key={index} className="grid gap-2 py-4 md:grid-cols-3 md:gap-4">
                    <dt className="font-semibold text-teal-900">{concept.label}</dt>
                    <dd className="whitespace-pre-wrap break-words leading-7 text-slate-700 md:col-span-2">
                      {concept.description}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
          </div>
          <aside className="min-w-0 space-y-5 xl:sticky xl:top-6">
          <div className="rounded-2xl bg-panel p-6 text-white">
            <div className="mb-4 inline-flex size-10 items-center justify-center rounded-xl bg-paper/15 text-xl" aria-hidden="true">✦</div>
            <h2 className="text-xl font-semibold">Ready to practice?</h2>
            <p className="mt-2 text-sm leading-6 text-paper/85">Work through {pack.questions.length} questions and explore the supporting source passages as you go.</p>
            <button type="button" className="mt-5 w-full rounded-lg bg-accent px-4 py-2.5 text-sm font-semibold text-on-accent transition-[filter] hover:brightness-105 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white" onClick={() => setParams({ tab: 'practice' })}>Go to practice <span aria-hidden="true">→</span></button>
          </div>
          {pack.aiGenerated && (
            <p className="text-sm leading-6 text-slate-600">AI generated study material. Check supporting passages when reviewing an answer.</p>
          )}
          <details className="rounded-2xl border border-slate-200 bg-white p-5">
            <summary className="cursor-pointer font-semibold text-slate-900">Original source passages <span className="font-normal text-slate-500">({pack.sourceParagraphs.length})</span></summary>
            <ol className="mt-4 divide-y divide-slate-200">
              {pack.sourceParagraphs.map((paragraph) => (
                <li key={paragraph.id} className="py-3">
                  <p className="text-xs font-semibold text-teal-800">Paragraph {paragraph.id}</p>
                  <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{paragraph.text}</p>
                  <div className="mt-2">
                    <ReadingLink source={{ lessonId: pack.lessonId, label: pack.sourceLabel }} quote={paragraph.text} />
                  </div>
                </li>
              ))}
            </ol>
          </details>
          </aside>
        </div>
      )}
      {tab === 'map' && <MindMap pack={pack} />}
      {tab === 'practice' && (
        <section className="grid overflow-hidden rounded-2xl border border-slate-200 bg-white sm:grid-cols-[minmax(0,1fr)_12rem]">
          <div className="space-y-4 p-6 sm:p-8">
          <h2 className="text-2xl font-semibold">Practice this chapter</h2>
          <p className="max-w-prose leading-7 text-slate-700">
            Answer {pack.questions.length} questions. After each answer, read the explanation and
            its source passage. Your progress is saved as you answer.
          </p>
          {start.isError && (
            <p role="alert" className="text-red-700">
              {errorMessage(start.error)}
            </p>
          )}
          <Button disabled={start.isPending} onClick={() => start.mutate()}>
            {start.isPending ? 'Starting…' : 'Start practice'}
          </Button>
          </div>
          <div className="flex flex-col justify-center border-t border-teal-100 bg-teal-50 p-6 text-teal-950 sm:border-l sm:border-t-0">
            <p className="text-5xl font-semibold tabular-nums">{pack.questions.length}</p>
            <p className="mt-2 text-sm font-medium">Practice questions</p>
            <p className="mt-1 text-xs leading-5 text-teal-800">With feedback and source references</p>
          </div>
        </section>
      )}
      {tab === 'revisit' && (
        <section>
          <h2 className="mb-4 text-lg font-semibold">Practice history</h2>
          {attempts.isPending ? (
            <Spinner label="Loading practice history…" />
          ) : attempts.isError ? (
            <p role="alert">
              {errorMessage(attempts.error)}{' '}
              <Button onClick={() => attempts.refetch()}>Try again</Button>
            </p>
          ) : (
            <>
              {attempts.data.items.slice(
                (page - 1) * attempts.data.pageSize,
                page * attempts.data.pageSize,
              ).length === 0 ? (
                <EmptyState title="No attempts for this pack on this page">
                  <Button onClick={() => setParams({ tab: 'practice' })}>Go to practice</Button>
                </EmptyState>
              ) : (
                <ul className="divide-y divide-slate-200 overflow-hidden rounded-2xl border border-slate-200 bg-white">
                  {attempts.data.items
                    .slice((page - 1) * attempts.data.pageSize, page * attempts.data.pageSize)
                    .map((attempt) => (
                      <li
                        key={attempt.id}
                        className="flex flex-wrap items-center justify-between gap-3 px-5 py-4"
                      >
                        <div className="flex flex-wrap items-center gap-3">
                          <span className={`rounded-lg px-3 py-2 text-sm font-semibold tabular-nums ${attempt.status === 'completed' ? 'bg-teal-50 text-teal-900' : 'bg-amber-50 text-amber-900'}`}>
                            {attempt.status === 'completed' ? `${attempt.score} / ${attempt.total}` : 'In progress'}
                          </span>
                          <span className="text-sm text-slate-600">{dateFmt.format(new Date(attempt.startedAt))}</span>
                        </div>
                        <Link
                          className={linkClass}
                          to={
                            attempt.status === 'completed'
                              ? `/attempts/${attempt.id}`
                              : `/practice/${attempt.id}`
                          }
                        >
                          {attempt.status === 'completed' ? 'Review results' : 'Continue practice'}
                        </Link>
                      </li>
                    ))}
                </ul>
              )}
              <nav
                aria-label="Practice history pages"
                className="mt-4 flex items-center justify-between gap-3"
              >
                <Button
                  variant="secondary"
                  disabled={page <= 1}
                  onClick={() => setParams({ tab: 'revisit', page: String(page - 1) })}
                >
                  Previous
                </Button>
                <span className="text-sm">
                  Page {page} of{' '}
                  {Math.max(1, Math.ceil(attempts.data.total / attempts.data.pageSize))}
                </span>
                <Button
                  variant="secondary"
                  disabled={page * attempts.data.pageSize >= attempts.data.total}
                  onClick={() => setParams({ tab: 'revisit', page: String(page + 1) })}
                >
                  Next
                </Button>
              </nav>
            </>
          )}
        </section>
      )}
    </>
  )
}

function Practice({ attemptId }: { attemptId: string }) {
  const attempt = useAttempt(attemptId)
  if (attempt.isPending) return <Spinner label="Loading practice…" />
  if (attempt.isError)
    return (
      <LoadError
        error={attempt.error}
        thing="Practice attempt"
        onRetry={() => attempt.refetch()}
        back={{ to: '/packs', label: 'Back to packs' }}
      />
    )
  return <Quiz key={attemptId} attemptId={attemptId} />
}

function Quiz({ attemptId }: { attemptId: string }) {
  const { data: attempt } = useAttempt(attemptId)
  const navigate = useNavigate()
  const [dialog, confirm] = useConfirm()
  const [index, setIndex] = useState(() =>
    Math.max(
      0,
      attempt!.items.findIndex((item) => !item.answered),
    ),
  )
  const cache = useQueryClient()
  const isExam = attempt!.mode === 'exam'
  const inProgress = attempt!.status === 'in_progress'

  const finish = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/attempts/{attempt_id}/finish', {
        params: { path: { attempt_id: attemptId } },
      })
      if (error || !data) throw error ?? new Error('Could not submit the exam.')
      return data
    },
    onSuccess: (data) => {
      cache.setQueryData(attemptKey(attemptId), data)
      void cache.invalidateQueries({ queryKey: ['attempts'], exact: false })
      void cache.invalidateQueries({ queryKey: reviewKey })
      navigate(`/attempts/${attemptId}`)
    },
  })

  const answer = useMutation({
    mutationFn: async ({ questionId, choice }: { questionId: string; choice: number }) => {
      const { data, error } = await api.POST('/api/v1/attempts/{attempt_id}/answers', {
        params: { path: { attempt_id: attemptId } },
        body: { questionId, choice },
      })
      if (error || !data) throw error ?? new Error('Could not save your answer.')
      return data
    },
    onSuccess: (data) => {
      cache.setQueryData(attemptKey(attemptId), {
        ...attempt!,
        status: data.status,
        score: data.score,
        total: data.total,
        items: attempt!.items.map((item) => (item.id === data.item.id ? data.item : item)),
      })
      void cache.invalidateQueries({ queryKey: ['attempts'], exact: false })
      void cache.invalidateQueries({ queryKey: reviewKey })
      // The last exam answer submits the exam: reload so every item shows its feedback.
      if (isExam && data.status === 'completed') void cache.invalidateQueries({ queryKey: attemptKey(attemptId) })
    },
    onError: (error) => {
      void cache.invalidateQueries({ queryKey: attemptKey(attemptId) })
      if (apiError(error)?.code === 'attempt_closed') {
        toast({ tone: 'info', title: 'Time is up', body: 'Your exam was submitted with the answers you saved.' })
        navigate(`/attempts/${attemptId}`)
      }
    },
  })

  async function submitExam() {
    const open = attempt!.items.filter((item) => !item.answered).length
    const ok = await confirm({
      title: 'Submit your exam?',
      body: open
        ? `${open} unanswered ${open === 1 ? 'question counts' : 'questions count'} as missed and will come back in spaced review.`
        : 'You will see your score and every explanation next.',
      confirmLabel: 'Submit exam',
    })
    if (ok) finish.mutate()
  }

  const item = attempt!.items[index]
  const answeredCount = attempt!.items.filter((question) => question.answered).length
  const back = attempt!.packId
    ? { to: `/packs/${attempt!.packId}`, label: 'Back to review' }
    : { to: '/practice', label: 'Back to practice' }
  return (
    <div className="mx-auto max-w-3xl">
      {dialog}
      <PageHeader
        title={attempt!.packTitle}
        actions={
          isExam && inProgress ? (
            <Button variant="secondary" onClick={submitExam} disabled={finish.isPending}>
              {finish.isPending ? 'Submitting…' : 'Submit exam'}
            </Button>
          ) : (
            <Link className={linkClass} to={back.to}>
              {back.label}
            </Link>
          )
        }
      />
      {isExam && inProgress && attempt!.deadlineAt && (
        <ExamTimer deadline={attempt!.deadlineAt} limit={attempt!.timeLimitSeconds ?? 0} onExpire={() => finish.mutate()} />
      )}
      {finish.isError && <p role="alert" className="mb-4 text-red-700">{errorMessage(finish.error)}</p>}
      <div className="mb-5 space-y-3 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <p className="font-semibold text-slate-900">Question {index + 1} of {attempt!.total}</p>
          <p className="text-slate-600"><span className="font-semibold text-teal-800">{answeredCount}</span> answered</p>
        </div>
        <div role="progressbar" aria-label="Questions answered" aria-valuenow={answeredCount} aria-valuemin={0} aria-valuemax={attempt!.total} className="h-2 overflow-hidden rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-brand transition-[width] duration-300" style={{ width: `${answeredCount / Math.max(1, attempt!.total) * 100}%` }} />
        </div>
        <div className="flex flex-wrap gap-2">
          {attempt!.items.map((question, questionIndex) => (
            <button
              key={question.id}
              type="button"
              aria-label={`Question ${questionIndex + 1}${question.answered ? ', answered' : ''}`}
              aria-current={index === questionIndex ? 'step' : undefined}
              disabled={answer.isPending || (!isExam && questionIndex > index && !question.answered && !attempt!.items.slice(0, questionIndex).every((entry) => entry.answered))}
              onClick={() => { answer.reset(); setIndex(questionIndex) }}
              className={`size-9 rounded-lg border text-sm font-semibold tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700 disabled:opacity-40 ${index === questionIndex ? 'border-brand bg-brand text-on-brand' : question.answered ? 'border-teal-100 bg-teal-50 text-teal-900' : 'border-slate-200 bg-white text-slate-700'}`}
            >{questionIndex + 1}</button>
          ))}
        </div>
      </div>
      <QuizItem
        key={item.id}
        item={item}
        exam={isExam && inProgress}
        pending={answer.isPending}
        error={answer.isError ? errorMessage(answer.error) : undefined}
        onAnswer={(choice) => answer.mutate({ questionId: item.id, choice })}
      />
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        <Button
          variant="secondary"
          disabled={index === 0 || answer.isPending}
          onClick={() => {
            answer.reset()
            setIndex(index - 1)
          }}
        >
          Previous question
        </Button>
        {index < attempt!.items.length - 1 ? (
          <Button
            disabled={(!isExam && !item.answered) || answer.isPending}
            onClick={() => {
              answer.reset()
              setIndex(index + 1)
            }}
          >
            {isExam && inProgress && !item.answered ? 'Skip for now' : 'Next question'}
          </Button>
        ) : isExam && inProgress ? (
          <Button onClick={submitExam} disabled={finish.isPending}>Submit exam</Button>
        ) : (
          attempt!.status === 'completed' && (
            <Link className={buttonClass()} to={`/attempts/${attemptId}`}>
              View results
            </Link>
          )
        )}
      </div>
    </div>
  )
}

/** Countdown for exams. Announces only at milestones so screen readers are not flooded. */
function ExamTimer({ deadline, limit, onExpire }: { deadline: string; limit: number; onExpire: () => void }) {
  const end = new Date(deadline).getTime()
  const [now, setNow] = useState(() => Date.now())
  const expired = useRef(false)
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [])
  const left = Math.max(0, Math.round((end - now) / 1000))
  useEffect(() => {
    if (left === 0 && !expired.current) {
      expired.current = true
      onExpire()
    }
  }, [left, onExpire])
  const minutes = Math.floor(left / 60)
  const seconds = left % 60
  const low = left <= 60
  const warn = left <= 5 * 60
  const milestone = left <= 0 ? 'Time is up' : left <= 60 ? '1 minute left' : left <= 300 ? '5 minutes left' : ''
  return (
    <div className={`sticky top-2 z-10 mb-4 flex items-center gap-3 rounded-xl border px-4 py-2.5 shadow-sm ${low ? 'border-red-300 bg-red-50 text-red-900' : warn ? 'border-amber-300 bg-amber-50 text-amber-950' : 'border-line bg-surface text-ink'}`}>
      <span className="text-sm font-medium">Time left</span>
      <span className="font-mono text-xl font-semibold tabular-nums" role="timer" aria-label={`${minutes} minutes ${seconds} seconds left`}>
        {String(minutes).padStart(2, '0')}:{String(seconds).padStart(2, '0')}
      </span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200" aria-hidden="true">
        <div className={`h-full rounded-full transition-[width] duration-1000 ${low ? 'bg-red-500' : warn ? 'bg-amber-500' : 'bg-brand'}`} style={{ width: `${limit ? Math.min(100, (left / limit) * 100) : 0}%` }} />
      </div>
      <span className="sr-only" aria-live="assertive">{milestone}</span>
    </div>
  )
}

function QuizItem({
  item,
  exam = false,
  pending,
  error,
  onAnswer,
}: {
  item: AttemptItem
  exam?: boolean
  pending: boolean
  error?: string
  onAnswer: (choice: number) => void
}) {
  const [choice, setChoice] = useState<number | null>(item.chosenChoice ?? null)
  return (
    <section className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 sm:p-8">
      <form
        onSubmit={(event) => {
          event.preventDefault()
          if (choice !== null) onAnswer(choice)
        }}
      >
        {item.kind && (
          <p className="mb-3 w-fit rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800">
            {KIND_LABEL[item.kind]}
          </p>
        )}
        <fieldset disabled={item.answered || pending} className="space-y-3">
          <legend className="mb-6 text-xl font-semibold leading-snug text-slate-950 sm:text-2xl">{item.prompt}</legend>
          {item.choices.map((option, index) => {
            const graded = item.answered && !!item.feedback
            const isAnswer = graded && item.feedback?.correctChoice === index
            const isMiss = graded && !isAnswer && choice === index
            return (
            <label
              key={index}
              className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3.5 transition-colors sm:p-4 ${isAnswer ? 'border-teal-400 bg-teal-50' : isMiss ? 'border-rose-300 bg-rose-50' : choice === index ? 'border-indigo-600 bg-indigo-50' : item.answered ? 'border-slate-200 bg-white opacity-70' : 'border-slate-200 bg-white hover:border-slate-400'}`}
            >
              <input
                className="size-4 shrink-0 accent-indigo-600"
                type="radio"
                name={`question-${item.id}`}
                value={index}
                checked={choice === index}
                onChange={() => setChoice(index)}
                required
              />
              <span className="min-w-0 flex-1 break-words leading-6"><span className="mr-2 font-semibold text-slate-600">{LETTERS[index]}.</span>{option}</span>
              {isAnswer && <ResultMark correct label="Correct answer" />}
              {isMiss && <ResultMark correct={false} label="Your answer" />}
            </label>
            )
          })}
        </fieldset>
        {!item.answered && (
          <Button type="submit" className="mt-5" disabled={choice === null || pending}>
            {pending ? 'Saving…' : exam ? 'Save answer' : 'Check answer'}
          </Button>
        )}
        {exam && item.answered && (
          <p role="status" className="mt-5 rounded-xl border border-line bg-sunken p-4 text-sm text-slate-700">
            Answer saved. You will see whether it was right after you submit the exam.
          </p>
        )}
      </form>
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      {item.answered && item.feedback && <Feedback item={item} />}
    </section>
  )
}

/** Check or cross badge; `label` adds visible text for screen readers and sighted users alike. */
function ResultMark({ correct, label }: { correct: boolean; label?: string }) {
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold ${correct ? 'text-teal-800' : 'text-rose-800'}`}>
      <span className={`grid size-5 place-items-center rounded-full text-white ${correct ? 'bg-teal-600' : 'bg-rose-600'}`} aria-hidden="true">
        <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="size-3">
          {correct ? <path d="m3.5 8.5 3 3 6-7" /> : <path d="m4.5 4.5 7 7m0-7-7 7" />}
        </svg>
      </span>
      {label && <span className="sr-only sm:not-sr-only">{label}</span>}
    </span>
  )
}

export function Feedback({ item }: { item: AttemptItem }) {
  const [reason, setReason] =
    useState<components['schemas']['ReportInput']['reason']>('wrong_answer')
  const report = useMutation({
    mutationFn: async () => {
      const { error } = await api.POST('/api/v1/reports', {
        body: { questionId: item.questionId!, reason },
      })
      if (error) throw error
    },
  })
  if (!item.feedback) return null
  const feedback = item.feedback
  return (
    <div className="space-y-4">
      <div
        role="status"
        className={`rounded-xl border p-4 sm:p-5 ${item.isCorrect ? 'border-teal-200 bg-teal-50 text-teal-950' : 'border-rose-200 bg-rose-50 text-rose-950'}`}
      >
        <p className="flex items-center gap-2 font-semibold">
          <ResultMark correct={!!item.isCorrect} />
          {item.isCorrect ? 'Correct' : 'Not quite'}
        </p>
        {!item.isCorrect && (
          <p className="mt-2 font-medium">
            Correct answer: {LETTERS[feedback.correctChoice]}. {item.choices[feedback.correctChoice]}
          </p>
        )}
        <p className="mt-2 leading-6">{feedback.explanation}</p>
        {isWorked(item.kind) && <p className="mt-2 text-sm font-medium">{WORKED_NOTE}</p>}
      </div>
      <details className="rounded-xl border border-slate-200 p-4">
        <summary className="cursor-pointer font-semibold text-indigo-700">
          Show source passage
        </summary>
        <div className="mt-3">
          <SourcePassage
            paragraphId={feedback.paragraphId}
            passage={feedback.passage}
            quote={feedback.quote}
          />
          {item.source && (
            <div className="mt-3">
              <ReadingLink source={item.source} quote={feedback.quote} />
            </div>
          )}
        </div>
      </details>
      {item.questionId && (
        <details className="px-1">
          <summary className="cursor-pointer text-sm text-slate-600">Report a problem</summary>
          <form
            className="mt-3 flex flex-wrap items-end gap-3"
            onSubmit={(event) => {
              event.preventDefault()
              report.mutate()
            }}
          >
            <label className="text-sm">
              Issue
              <select
                className={inputClass}
                value={reason}
                disabled={report.isSuccess}
                onChange={(event) =>
                  setReason(event.target.value as components['schemas']['ReportInput']['reason'])
                }
              >
                <option value="wrong_answer">Answer seems incorrect</option>
                <option value="unsupported_source">Source does not support the answer</option>
                <option value="unclear_question">Question is unclear</option>
              </select>
            </label>
            <Button
              variant="secondary"
              type="submit"
              disabled={report.isPending || report.isSuccess}
            >
              {report.isSuccess ? 'Reported' : 'Send report'}
            </Button>
            {report.isError && (
              <p role="alert" className="text-sm text-red-700">
                {errorMessage(report.error)}
              </p>
            )}
          </form>
        </details>
      )}
    </div>
  )
}
