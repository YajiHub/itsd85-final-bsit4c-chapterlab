import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Button } from '../components/Button'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { useExamSources, useReviewSummary, useStartExam, useStartReview, type ReviewSummary } from '../lib/practice'
import { cardClass, inputClass, linkClass, plural } from '../lib/styles'

const weekday = new Intl.DateTimeFormat(undefined, { weekday: 'short' })
const longDate = new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' })

export default function PracticeHub() {
  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Practice" />
      <p className="mb-7 max-w-2xl text-sm leading-relaxed text-slate-600">
        Spaced review brings back the questions you missed just before you would forget them. Exams mix questions from your lessons against the clock.
      </p>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <ReviewPanel />
        <ExamPanel />
      </div>
    </div>
  )
}

function ReviewPanel() {
  const summary = useReviewSummary()
  const start = useStartReview()
  if (summary.isPending) return <section className={`p-6 ${cardClass}`}><Spinner label="Loading your review schedule…" /></section>
  if (summary.isError) return <LoadError error={summary.error} thing="Review schedule" onRetry={() => summary.refetch()} back={{ to: '/', label: 'Back to dashboard' }} />
  const data = summary.data
  return (
    <section aria-labelledby="review-heading" className={`overflow-hidden ${cardClass}`}>
      <div className="bg-panel p-6 text-white sm:p-7">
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
      <div className="space-y-6 p-6 sm:p-7">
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

function WeekChart({ days }: { days: ReviewSummary['upcoming'] }) {
  const max = Math.max(1, ...days.map((d) => d.count))
  return (
    <figure>
      <figcaption className="mb-2 text-sm font-semibold text-ink">Next 7 days</figcaption>
      <ol className="flex h-28 items-end gap-2" aria-label="Questions due each day">
        {days.map((day, i) => {
          const date = new Date(`${day.day}T12:00:00`)
          const name = i === 0 ? 'Today' : weekday.format(date)
          return (
            <li key={day.day} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
              <span className="text-xs tabular-nums text-slate-600">{day.count || ''}</span>
              <span
                className={`w-full rounded-t-md ${i === 0 ? 'bg-brand' : 'bg-teal-200'}`}
                style={{ height: `${day.count ? Math.max(8, (day.count / max) * 72) : 2}px` }}
                aria-hidden="true"
              />
              <span className="text-xs text-slate-600">{name}</span>
              <span className="sr-only">: {plural(day.count, 'question')}</span>
            </li>
          )
        })}
      </ol>
    </figure>
  )
}

const COUNTS = [5, 10, 20, 30, 40, 60]
const MINUTES = [10, 20, 30, 45, 60, 90, 120]

function ExamPanel() {
  const sources = useExamSources()
  const start = useStartExam()
  const [params] = useSearchParams()
  const [chosen, setChosen] = useState<Set<string>>(() => new Set(params.getAll('lesson')))
  const [count, setCount] = useState(20)
  const [minutes, setMinutes] = useState(30)
  const [error, setError] = useState<string>()

  const list = sources.data ?? []
  const available = list.filter((s) => !chosen.size || chosen.has(s.lessonId)).reduce((sum, s) => sum + s.questionCount, 0)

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
    if (!available) return setError('Choose lessons that have study packs.')
    start.mutate({ lessonIds: [...chosen], questionCount: Math.max(5, Math.min(count, available)), minutes })
  }

  return (
    <section aria-labelledby="exam-heading" className={`p-6 sm:p-7 ${cardClass}`}>
      <h2 id="exam-heading" className="text-lg font-semibold text-ink">Exam mode</h2>
      <p className="mt-1 text-sm leading-6 text-slate-600">
        Random questions from the lessons you pick, with a timer. You see your score and explanations only after you submit, like the real thing.
      </p>
      {sources.isPending ? (
        <Spinner label="Loading lessons…" />
      ) : sources.isError ? (
        <p role="alert" className="mt-4 text-red-700">{errorMessage(sources.error)}</p>
      ) : !list.length ? (
        <p className="mt-5 rounded-xl bg-sunken p-4 text-sm text-slate-700">
          Generate a study pack in one of your <Link to="/lessons" className={linkClass}>lessons</Link> first; exams draw on their questions.
        </p>
      ) : (
        <form onSubmit={submit} className="mt-5 space-y-5" noValidate>
          <fieldset>
            <legend className="mb-2 text-sm font-semibold text-ink">Lessons <span className="font-normal text-slate-600">({chosen.size ? `${chosen.size} chosen` : 'all'})</span></legend>
            <ul className="max-h-64 space-y-1.5 overflow-y-auto pr-1">
              {list.map((source) => (
                <li key={source.lessonId}>
                  <label className={`flex cursor-pointer items-center gap-3 rounded-lg border p-3 text-sm ${chosen.has(source.lessonId) ? 'border-brand bg-indigo-50' : 'border-line hover:border-slate-400'}`}>
                    <input type="checkbox" checked={chosen.has(source.lessonId)} onChange={() => toggle(source.lessonId)} className="size-4 accent-[var(--color-brand)]" />
                    <span className="min-w-0 flex-1 break-words font-medium text-ink">{source.title}</span>
                    <span className="shrink-0 text-xs text-slate-600">{plural(source.questionCount, 'question')}</span>
                  </label>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-slate-600">Leave all unticked to draw from every lesson.</p>
          </fieldset>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="exam-count" className="mb-1.5 block text-sm font-semibold text-ink">Questions</label>
              <select id="exam-count" value={count} onChange={(e) => setCount(Number(e.target.value))} className={inputClass}>
                {COUNTS.map((n) => (
                  <option key={n} value={n} disabled={n > Math.max(available, 5)}>{n}</option>
                ))}
              </select>
              <p className="mt-1 text-xs text-slate-600">Up to {plural(available, 'question')} available</p>
            </div>
            <div>
              <label htmlFor="exam-minutes" className="mb-1.5 block text-sm font-semibold text-ink">Time limit</label>
              <select id="exam-minutes" value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} className={inputClass}>
                {MINUTES.map((n) => (
                  <option key={n} value={n}>{n} minutes</option>
                ))}
              </select>
              <p className="mt-1 text-xs text-slate-600">About {Math.round((minutes * 60) / Math.max(1, Math.min(count, available)))} seconds a question</p>
            </div>
          </div>
          {(error || start.isError) && <p role="alert" className="text-sm text-red-700">{error ?? errorMessage(start.error)}</p>}
          <Button type="submit" disabled={start.isPending || !available}>
            {start.isPending ? 'Starting…' : 'Start exam'}
          </Button>
        </form>
      )}
    </section>
  )
}
