import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, apiError } from '../api/client'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { WeekChart } from '../components/WeekChart'
import { errorMessage } from '../lib/errors'
import { QUESTION_FORMAT_OPTIONS, useExamSources, useReviewSummary, useStartExam, useStartReview, type SingleQuestionFormat } from '../lib/practice'
import { cardClass, inputClass, linkClass, plural } from '../lib/styles'
import { toast } from '../lib/toast'

const longDate = new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' })
const shortDate = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })

export default function PracticeHub() {
  function scrollToSection(id: string) {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })
  }

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Practice" />
      <p className="mb-4 max-w-2xl text-sm leading-relaxed text-slate-600 sm:mb-5">
        Spaced review brings back the questions you missed just before you would forget them. Exams mix questions from your lessons against the clock.
      </p>
      <nav aria-label="Practice sections" className="mb-5 flex flex-wrap gap-2 lg:hidden">
        <a
          href="#review-section"
          onClick={(event) => {
            event.preventDefault()
            scrollToSection('review-section')
          }}
          className="inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-3.5 text-sm font-medium text-ink transition-colors hover:border-slate-400 hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Spaced review
        </a>
        <a
          href="#exam-section"
          onClick={(event) => {
            event.preventDefault()
            scrollToSection('exam-section')
          }}
          className="inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-3.5 text-sm font-medium text-ink transition-colors hover:border-slate-400 hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Exam mode
        </a>
        <a
          href="#recent-section"
          onClick={(event) => {
            event.preventDefault()
            scrollToSection('recent-section')
          }}
          className="inline-flex min-h-10 items-center rounded-full border border-line bg-surface px-3.5 text-sm font-medium text-ink transition-colors hover:border-slate-400 hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Recent exams
        </a>
        <Link
          to="/learning"
          className="inline-flex min-h-10 items-center rounded-full border border-indigo-200 bg-indigo-50 px-3.5 text-sm font-semibold text-indigo-700 transition-colors hover:bg-indigo-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          Learning hub →
        </Link>
      </nav>
      <div className={`mb-6 flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:mb-7 sm:px-5 sm:py-3.5 ${cardClass}`}>
        <p className="text-sm text-slate-700">
          Track mastery, run adaptive practice, study flashcards, and plan your exam prep.
        </p>
        <Link to="/learning" className={`${linkClass} text-sm`}>
          Open Learning Hub for mastery, adaptive practice, flashcards &amp; study planner →
        </Link>
      </div>
      <div className="grid items-start gap-5 sm:gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <ReviewPanel />
        <ExamPanel />
      </div>
      <RecentSessionsPanel />
    </div>
  )
}

function ReviewPanel() {
  const summary = useReviewSummary()
  const start = useStartReview()
  if (summary.isPending) return <section id="review-section" className={`scroll-mt-20 p-4 sm:p-6 ${cardClass}`}><Spinner label="Loading your review schedule…" /></section>
  if (summary.isError) return <LoadError error={summary.error} thing="Review schedule" onRetry={() => summary.refetch()} back={{ to: '/', label: 'Back to dashboard' }} />
  const data = summary.data
  return (
    <section id="review-section" aria-labelledby="review-heading" className={`scroll-mt-20 overflow-hidden ${cardClass}`}>
      <div className="bg-panel p-4 text-white sm:p-6 lg:p-7">
        <h2 id="review-heading" className="text-sm font-medium text-paper/80">Spaced review</h2>
        <p className="mt-1 text-3xl font-semibold">{data.due ? `${plural(data.due, 'question')} due` : 'All caught up'}</p>
        <p className="mt-2 text-sm leading-6 text-paper/85">
          {data.due
            ? 'A short session now keeps them fresh. Right answers come back later; misses return tomorrow.'
            : data.nextDueAt
              ? `Next review: ${longDate.format(new Date(data.nextDueAt))}.`
              : 'Questions you miss in practice or exams will be scheduled here.'}
        </p>
        {data.due > 0 && (
          <button
            type="button"
            disabled={start.isPending}
            onClick={() => start.mutate(undefined)}
            className="mt-5 inline-flex min-h-11 items-center gap-2 rounded-lg bg-accent px-5 text-sm font-semibold text-on-accent transition-[filter] hover:brightness-105 disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
          >
            {start.isPending ? 'Starting…' : `Start review (${Math.min(data.due, 20)} questions)`} →
          </button>
        )}
        {start.isError && <p role="alert" className="mt-3 text-sm text-paper">{errorMessage(start.error)}</p>}
      </div>
      <div className="space-y-5 p-4 sm:space-y-6 sm:p-6 lg:p-7">
        <WeekChart days={data.upcoming} />
        <dl className="grid grid-cols-2 gap-3 text-center">
          <div className="rounded-xl bg-sunken p-3"><dt className="text-xs text-slate-600">In review</dt><dd className="text-xl font-semibold tabular-nums text-ink">{data.scheduled}</dd></div>
          <div className="rounded-xl bg-sunken p-3"><dt className="text-xs text-slate-600">Mastered</dt><dd className="text-xl font-semibold tabular-nums text-ink">{data.mastered}</dd></div>
        </dl>
        {data.packs.length > 0 && (
          <div>
            <h3 className="mb-2 text-sm font-semibold text-ink">Due by study pack</h3>
            <ul className="divide-y divide-slate-200">
              {data.packs.map((pack) => (
                <li key={pack.packId} className="flex items-center gap-3 py-2.5">
                  <Link to={`/packs/${pack.packId}`} className={`${linkClass} min-w-0 flex-1 break-words text-sm`}>{pack.packTitle}</Link>
                  <span className="text-xs tabular-nums text-slate-600">{pack.due} due</span>
                  <Button variant="secondary" className="!min-h-9 !px-3 text-xs" disabled={start.isPending} onClick={() => start.mutate(pack.packId)} aria-label={`Review ${pack.packTitle}`}>
                    Review
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="text-xs leading-5 text-slate-600">Gaps grow as you remember: 1, 3, 7, 16, then 35 days. A question is mastered after five right answers in a row.</p>
      </div>
    </section>
  )
}

const COUNTS = [5, 10, 15, 20, 30, 50, 70, 100]
const MINUTES = [10, 20, 30, 45, 60, 90, 120, 180]

function ExamPanel() {
  const [fresh, setFresh] = useState(false)
  const [difficulty, setDifficulty] = useState<'mixed' | 'basic' | 'intermediate' | 'advanced'>('mixed')
  const [selectedFormats, setSelectedFormats] = useState<SingleQuestionFormat[]>(['multiple_choice', 'true_false', 'identification'])
  const questionFormat = selectedFormats.length === 1 ? selectedFormats[0] : 'mixed'

  function toggleFormat(format: SingleQuestionFormat) {
    setSelectedFormats((prev) =>
      prev.includes(format) ? prev.filter((item) => item !== format) : [...prev, format]
    )
  }
  const sources = useExamSources(fresh)
  const start = useStartExam()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [params] = useSearchParams()
  const [chosen, setChosen] = useState<Set<string>>(() => new Set(params.getAll('lesson')))
  const [count, setCount] = useState(20)
  const [minutes, setMinutes] = useState(30)
  const [error, setError] = useState<string>()
  const [pollingSince, setPollingSince] = useState<number | null>(null)
  const submittedAtRef = useRef<number>(0)

  const list = sources.data ?? []
  const available = list.filter((s) => !chosen.size || chosen.has(s.lessonId)).reduce((sum, s) => sum + s.questionCount, 0)
  const selected = list.filter((source) => chosen.has(source.lessonId))
  const canStart = fresh
    ? selected.length >= 1 && selected.length <= 5 && selectedFormats.length > 0
    : available > 0

  useEffect(() => {
    if (pollingSince === null) return
    let cancelled = false
    const maxWaitMs = 6 * 60_000

    async function checkAttempts() {
      if (cancelled) return
      if (Date.now() - pollingSince! > maxWaitMs) {
        setPollingSince(null)
        setError('Generation took too long to finish. Check Recent exams & sessions below or try again.')
        return
      }
      try {
        const { data } = await api.GET('/api/v1/attempts', {
          params: { query: { page: 1, limit: 5, sort: 'newest' } },
        })
        if (cancelled || !data) return
        const match = data.data.find(
          (row) => row.mode === 'exam' && Date.parse(row.startedAt) >= pollingSince! - 15_000,
        )
        if (match) {
          setPollingSince(null)
          void queryClient.invalidateQueries({ queryKey: ['attempts'] })
          navigate(`/practice/${match.id}`)
        }
      } catch {
        // Transient network hiccup while polling; try again on next tick.
      }
    }

    void checkAttempts()
    const timer = window.setInterval(() => void checkAttempts(), 5000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [pollingSince, navigate, queryClient])

  function toggle(id: string) {
    setChosen((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
    setError(undefined)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!canStart) return setError(fresh ? 'Choose 1 to 5 lessons with material.' : 'Choose lessons that have study packs.')
    setError(undefined)
    setPollingSince(null)
    submittedAtRef.current = Date.now()
    start.mutate(
      {
        lessonIds: selected.map((s) => s.lessonId),
        questionCount: fresh ? Math.min(count, 100) : Math.max(5, Math.min(count, available)),
        minutes,
        fresh,
        difficulty,
        questionFormat,
        questionFormats: selectedFormats,
      },
      {
        onError: (err) => {
          if (!fresh) return
          const parsed = apiError(err)
          const hasStructuredCode = typeof parsed?.code === 'string' && parsed.code.length > 0
          // Cloudflare Tunnel drops HTTP connections at 100s while the backend keeps building large exams.
          // Poll /api/v1/attempts automatically when the request times out or hits an in-progress 409 lock.
          if (!hasStructuredCode || parsed?.code === 'conflict') {
            setPollingSince(submittedAtRef.current || Date.now())
          }
        },
      },
    )
  }

  return (
    <section id="exam-section" aria-labelledby="exam-heading" className={`scroll-mt-20 p-4 sm:p-6 lg:p-7 ${cardClass}`}>
      <h2 id="exam-heading" className="text-lg font-semibold text-ink">Exam mode</h2>
      <p className="mt-1 text-sm leading-6 text-slate-600">
        Random questions from the lessons you pick, with a timer. You see your score and explanations only after you submit, like the real thing.
      </p>
      <label className="mt-5 block text-sm font-semibold text-ink">Exam source
        <select className={inputClass} disabled={start.isPending || pollingSince !== null} value={fresh ? 'fresh' : 'bank'} onChange={(e) => { setFresh(e.target.value === 'fresh'); setChosen(new Set()); setCount(20); setError(undefined); setPollingSince(null) }}>
          <option value="bank">Saved question bank</option><option value="fresh">Generate fresh mock exam</option>
        </select>
      </label>
      {fresh && <p className="mt-2 text-xs leading-5 text-slate-600">Choose up to five lessons. The AI samples their readings to create a new private exam of up to 100 questions (large exams generate in parallel batches of 15). This uses one generation allowance, and the timer starts only after generation finishes.</p>}
      {sources.isPending ? (
        <Spinner label="Loading lessons…" />
      ) : sources.isError ? (
        <p role="alert" className="mt-4 text-red-700">{errorMessage(sources.error)}</p>
      ) : !list.length ? (
        <p className="mt-5 rounded-xl bg-sunken p-4 text-sm text-slate-700">
          {fresh ? 'Add notes or materials to a lesson first.' : 'Generate a study pack in one of your lessons first; exams draw on saved questions.'} <Link to="/lessons" className={linkClass}>Open lessons</Link>.
        </p>
      ) : (
        <form onSubmit={submit} className="mt-5 space-y-5" noValidate>
          <fieldset>
            <legend className="mb-2 text-sm font-semibold text-ink">Lessons <span className="font-normal text-slate-600">({chosen.size ? `${chosen.size} chosen` : fresh ? 'choose lessons' : 'all'})</span></legend>
            <ul className="max-h-64 space-y-1.5 overflow-y-auto pr-1">
              {list.map((source) => (
                <li key={source.lessonId}>
                  <label className={`flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm ${chosen.has(source.lessonId) ? 'border-brand bg-indigo-50' : 'border-line hover:border-slate-400'}`}>
                    <input type="checkbox" checked={chosen.has(source.lessonId)} onChange={() => toggle(source.lessonId)} className="size-4 accent-[var(--color-brand)]" />
                    <span className="min-w-0 flex-1 break-words font-medium text-ink">{source.title}</span>
                    <span className="shrink-0 text-xs text-slate-600">{fresh ? 'Reading material' : plural(source.questionCount, 'question')}</span>
                  </label>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-slate-600">{fresh ? 'Select one to five lessons to sample.' : 'Leave all unticked to draw from every lesson.'}</p>
          </fieldset>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="exam-count" className="mb-1.5 block text-sm font-semibold text-ink">Questions</label>
              <select id="exam-count" value={count} onChange={(e) => setCount(Number(e.target.value))} className={inputClass}>
                {COUNTS.map((n) => (
                  <option key={n} value={n} disabled={!fresh && n > Math.max(available, 5)}>{n}</option>
                ))}
              </select>
              <p className="mt-1 text-xs text-slate-600">{fresh ? 'Up to 100 newly generated questions' : `Up to ${plural(available, 'question')} available`}</p>
            </div>
            <div>
              <label htmlFor="exam-minutes" className="mb-1.5 block text-sm font-semibold text-ink">Time limit</label>
              <select id="exam-minutes" value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} className={inputClass}>
                {MINUTES.map((n) => (
                  <option key={n} value={n}>{n} minutes</option>
                ))}
              </select>
              <p className="mt-1 text-xs text-slate-600">About {Math.round((minutes * 60) / Math.max(1, fresh ? count : Math.min(count, available)))} seconds a question</p>
            </div>
          </div>
          {fresh && (
            <div className="space-y-4">
              <div>
                <label htmlFor="exam-difficulty" className="mb-1.5 block text-sm font-semibold text-ink">Difficulty</label>
                <select id="exam-difficulty" className={inputClass} value={difficulty} disabled={start.isPending || pollingSince !== null} onChange={(e) => setDifficulty(e.target.value as typeof difficulty)}>
                  <option value="mixed">Mixed</option>
                  <option value="basic">Basic</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
              <fieldset disabled={start.isPending || pollingSince !== null}>
                <legend className="mb-2 text-sm font-semibold text-ink">Question formats</legend>
                <div className="flex flex-wrap gap-2">
                  {QUESTION_FORMAT_OPTIONS.map((opt) => {
                    const checked = selectedFormats.includes(opt.value)
                    return (
                      <label
                        key={opt.value}
                        className={`inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1.5 text-sm transition-colors ${
                          checked ? 'border-brand bg-indigo-50 font-semibold text-ink' : 'border-line bg-surface text-slate-700 hover:border-slate-400'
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
                <p className="mt-2 text-xs text-slate-600">Tick one format, or tick several to build a custom mixed exam.</p>
              </fieldset>
            </div>
          )}
          {(error || (start.isError && pollingSince === null)) && (
            <p role="alert" className="text-sm text-red-700">{error ?? errorMessage(start.error)}</p>
          )}
          {(start.isPending || pollingSince !== null) && fresh && (
            <div role="status" aria-live="polite" className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-sm text-ink">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="font-semibold">
                  {pollingSince !== null
                    ? 'Still generating your fresh mock exam in the background…'
                    : 'Generating your fresh mock exam…'}
                </p>
                {pollingSince !== null && (
                  <button
                    type="button"
                    onClick={() => setPollingSince(null)}
                    className="text-xs font-medium text-slate-600 underline hover:text-ink"
                  >
                    Cancel waiting
                  </button>
                )}
              </div>
              <p className="mt-1 text-xs leading-5 text-slate-600">
                {pollingSince !== null
                  ? 'Large exams can take 2 to 4 minutes. Your exam will open automatically as soon as it finishes, or appear under Recent exams & sessions below.'
                  : 'Usually takes 30 to 90 seconds (longer for 50–100 items). Keep this page open — your exam will open automatically when ready.'}
              </p>
              <div className="progress-indeterminate mt-3 h-1.5 rounded-full bg-indigo-200/70" aria-hidden="true" />
            </div>
          )}
          <Button type="submit" disabled={start.isPending || pollingSince !== null || !canStart}>
            {start.isPending || pollingSince !== null ? (fresh ? 'Generating exam…' : 'Starting…') : fresh ? 'Generate and start exam' : 'Start exam'}
          </Button>
        </form>
      )}
    </section>
  )
}

function RecentSessionsPanel() {
  const queryClient = useQueryClient()
  const [confirmDialog, confirm] = useConfirm()
  const [page, setPage] = useState(1)
  const attempts = useQuery({
    queryKey: ['attempts', 'practice-hub-recent', page],
    queryFn: async ({ signal }) => {
      const { data, error } = await api.GET('/api/v1/attempts', {
        params: { query: { page, limit: 8, sort: 'newest' } },
        signal,
      })
      if (error || !data) throw error ?? new Error('Could not load recent sessions.')
      return { rows: data.data, meta: data.meta }
    },
  })
  const rows = attempts.data?.rows ?? []
  const meta = attempts.data?.meta
  const deleteAttempt = useMutation({
    mutationFn: async (id: string) => {
      const { error } = await api.DELETE('/api/v1/attempts/{attempt_id}', {
        params: { path: { attempt_id: id } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      if (rows.length === 1 && page > 1) {
        setPage((p) => Math.max(1, p - 1))
      }
      await queryClient.invalidateQueries({ queryKey: ['attempts'] })
      toast({ tone: 'info', title: 'Session deleted' })
    },
    onError: (err) => {
      toast({ tone: 'error', title: 'Could not delete session', body: errorMessage(err) })
    },
  })

  async function handleDelete(id: string, title: string) {
    const confirmed = await confirm({
      title: 'Delete this session?',
      body: `This will permanently remove "${title}" and its saved answers.`,
      confirmLabel: 'Delete',
      tone: 'danger',
    })
    if (confirmed) deleteAttempt.mutate(id)
  }

  return (
    <section id="recent-section" aria-labelledby="recent-sessions-heading" className={`mt-6 scroll-mt-20 p-4 sm:p-6 lg:p-7 ${cardClass}`}>
      {confirmDialog}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="recent-sessions-heading" className="text-lg font-semibold text-ink">
            Recent exams &amp; sessions
          </h2>
          <p className="mt-0.5 text-sm text-slate-600">
            Generated mock exams and practice attempts appear here — resume any in-progress exam or review past results.
          </p>
        </div>
        <Button
          variant="secondary"
          className="!min-h-9 !px-3 text-xs"
          disabled={attempts.isFetching}
          onClick={() => void attempts.refetch()}
        >
          {attempts.isFetching ? 'Refreshing…' : 'Refresh'}
        </Button>
      </div>

      {attempts.isPending ? (
        <div className="mt-4">
          <Spinner label="Loading recent exams…" />
        </div>
      ) : attempts.isError ? (
        <p role="alert" className="mt-4 text-sm text-red-700">
          {errorMessage(attempts.error)}
        </p>
      ) : !rows.length ? (
        <p className="mt-4 rounded-xl bg-sunken p-4 text-sm text-slate-600">
          No exams or practice sessions yet. Start one above and it will be saved here automatically.
        </p>
      ) : (
        <ul className="mt-4 divide-y divide-line">
          {rows.map((attempt) => {
            const inProgress = attempt.status === 'in_progress'
            const isDeleting = deleteAttempt.isPending && deleteAttempt.variables === attempt.id
            return (
              <li
                key={attempt.id}
                className="flex flex-col gap-2 py-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-ink">{attempt.packTitle}</span>
                    <span className="rounded-full border border-line bg-surface-2 px-2 py-0.5 text-xs font-medium capitalize text-slate-700">
                      {attempt.mode}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                        inProgress
                          ? 'bg-amber-100 text-amber-900'
                          : 'bg-teal-100 text-teal-900'
                      }`}
                    >
                      {inProgress ? 'In progress' : `${attempt.score}/${attempt.total}`}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-600">
                    {plural(attempt.total, 'question')} · started {shortDate.format(new Date(attempt.startedAt))}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-3">
                  <Link
                    to={inProgress ? `/practice/${attempt.id}` : `/attempts/${attempt.id}`}
                    className={`${linkClass} text-sm font-semibold`}
                  >
                    {inProgress ? (attempt.mode === 'exam' ? 'Resume exam →' : 'Resume →') : 'View results →'}
                  </Link>
                  <Button
                    variant="danger"
                    className="!min-h-8 !px-2.5 text-xs"
                    disabled={deleteAttempt.isPending}
                    aria-label={`Delete ${attempt.packTitle} session`}
                    onClick={() => void handleDelete(attempt.id, attempt.packTitle)}
                  >
                    {isDeleting ? 'Deleting…' : 'Delete'}
                  </Button>
                </div>
              </li>
            )
          })}
        </ul>
      )}
      {meta && meta.total_pages > 1 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
          <Button
            variant="secondary"
            className="!min-h-9 !px-3 text-xs"
            disabled={page <= 1 || attempts.isFetching}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            Previous
          </Button>
          <span className="text-xs font-medium tabular-nums text-slate-600">
            Page {meta.page} of {meta.total_pages} ({meta.total} total)
          </span>
          <Button
            variant="secondary"
            className="!min-h-9 !px-3 text-xs"
            disabled={page >= meta.total_pages || attempts.isFetching}
            onClick={() => setPage((p) => Math.min(meta.total_pages, p + 1))}
          >
            Next
          </Button>
        </div>
      )}
    </section>
  )
}
