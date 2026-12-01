import { Link } from 'react-router-dom'
import { useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { Spinner } from '../components/Spinner'
import { StudyIcon } from '../components/StudyIcon'
import { WeekChart } from '../components/WeekChart'
import { errorMessage } from '../lib/errors'
import { useReviewSummary, useStartReview } from '../lib/practice'
import { cardClass, plural } from '../lib/styles'

type Attempt = components['schemas']['AttemptSummary']

const MODE: Record<Attempt['mode'], string> = { practice: 'Practice', retry: 'Retry', review: 'Spaced review', exam: 'Exam' }

/** "today", "yesterday", or "Nov 27". */
function when(iso: string, today: Date) {
  const day = new Date(iso)
  const days = Math.round((new Date(today.toDateString()).getTime() - new Date(day.toDateString()).getTime()) / 86_400_000)
  if (days === 0) return 'today'
  if (days === 1) return 'yesterday'
  return day.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

export default function Dashboard() {
  const [today] = useState(() => new Date())
  const overview = useQuery({
    queryKey: ['dashboard'],
    queryFn: async () => {
      const [lessons, packs, attempts] = await Promise.all([
        api.GET('/api/v1/lessons', { params: { query: { page: 1 } } }),
        api.GET('/api/v1/packs', { params: { query: { page: 1 } } }),
        api.GET('/api/v1/attempts', { params: { query: { page: 1 } } }),
      ])
      if (lessons.error || packs.error || attempts.error) throw lessons.error || packs.error || attempts.error
      if (!lessons.data || !packs.data || !attempts.data) throw new Error('Could not load your study history.')
      return { lessons: lessons.data, packs: packs.data, attempts: attempts.data }
    },
  })
  const data = overview.data
  const counts = data
    ? [plural(data.lessons.meta.total, 'lesson'), plural(data.packs.meta.total, 'study pack'), plural(data.attempts.meta.total, 'quiz attempt')]
    : []
  return (
    <>
      <header className="mb-7">
        <h1 className="display-title text-4xl leading-tight sm:text-5xl">Your study space</h1>
        <p className="mt-2 text-slate-600">
          <time dateTime={today.toISOString().slice(0, 10)}>{today.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}</time>
          {counts.map((count) => <span key={count}> · {count}</span>)}
        </p>
      </header>
      {overview.isPending && <Spinner label="Loading your study history" />}
      {overview.isError && (
        <p role="alert" className="mt-4 text-red-800">
          {errorMessage(overview.error, 'Could not load your study history.')}
        </p>
      )}
      {data && (
        <>
          <NextStep
            inProgress={data.attempts.data.find((attempt) => attempt.status !== 'completed')}
            latestPack={data.packs.data[0]}
            hasLessons={data.lessons.meta.total > 0}
          />
          <StudyGlance attempts={data.attempts.data} />
          <div className="mt-10 grid gap-10 lg:grid-cols-2 lg:gap-12">
            <ListSection title="Study packs" all={{ to: '/packs', label: 'All study packs' }} empty="No packs yet. Generate one from a saved lesson.">
              {data.packs.data.slice(0, 5).map((pack) => (
                <Row key={pack.id} to={`/packs/${pack.id}`} title={pack.title} meta={`Made ${when(pack.createdAt, today)}`} end="Review" />
              ))}
            </ListSection>
            <ListSection title="Recent practice" all={{ to: '/practice', label: 'All practice' }} empty="Your quiz progress will appear here.">
              {data.attempts.data.slice(0, 5).map((attempt) => (
                <Row
                  key={attempt.id}
                  to={attempt.status === 'completed' ? `/attempts/${attempt.id}` : `/practice/${attempt.id}`}
                  title={attempt.packTitle}
                  meta={`${MODE[attempt.mode]} · ${when(attempt.completedAt ?? attempt.startedAt, today)}`}
                  end={attempt.status === 'completed' ? `${attempt.score} of ${attempt.total}` : 'Resume'}
                  endNote={attempt.status === 'completed' ? ' correct' : undefined}
                />
              ))}
            </ListSection>
          </div>
        </>
      )}
    </>
  )
}

/**
 * The one thing to do next, in the dark panel: finish what is open, then due review, then the
 * newest pack, then a first lesson. Due review that is not the main step stays one quiet line.
 */
function NextStep({ inProgress, latestPack, hasLessons }: { inProgress?: Attempt; latestPack?: components['schemas']['PackSummary']; hasLessons: boolean }) {
  const review = useReviewSummary()
  const start = useStartReview()
  const due = review.data?.due ?? 0
  const reviewAction = (
    <button type="button" onClick={() => start.mutate(undefined)} disabled={start.isPending} className="cta-accent">
      {start.isPending ? 'Starting…' : 'Start review'} <StudyIcon name="arrow" width={18} height={18} />
    </button>
  )
  const step = inProgress
    ? {
        title: inProgress.packTitle,
        body: `${MODE[inProgress.mode]} in progress, ${plural(inProgress.total, 'question')}. Your answers so far are saved.`,
        action: <Link to={`/practice/${inProgress.id}`} className="cta-accent">Resume {inProgress.mode === 'exam' ? 'exam' : 'practice'} <StudyIcon name="arrow" width={18} height={18} /></Link>,
      }
    : due
      ? {
          title: `${plural(due, 'review question')} due today`,
          body: 'Questions you missed earlier, timed to come back just before you forget them.',
          action: reviewAction,
        }
      : latestPack
        ? {
            title: latestPack.title,
            body: 'Your newest study pack. Read the concepts, then practice the questions.',
            action: <Link to={`/packs/${latestPack.id}`} className="cta-accent">Study this pack <StudyIcon name="arrow" width={18} height={18} /></Link>,
          }
        : {
            title: hasLessons ? 'Make your first study pack' : 'Add your first lesson',
            body: hasLessons
              ? 'Open a lesson and generate a pack of explanations and source-linked questions.'
              : 'Paste notes or upload a chapter, and ChapterLab turns it into explanations and practice.',
            action: <Link to={hasLessons ? '/lessons' : '/lessons/new'} className="cta-accent">{hasLessons ? 'Open lessons' : 'Add study material'} <StudyIcon name="arrow" width={18} height={18} /></Link>,
          }
  return (
    <>
      <section aria-labelledby="next-heading" className="flex flex-wrap items-center justify-between gap-6 rounded-2xl bg-panel p-6 text-paper sm:p-8">
        <div className="min-w-0 max-w-xl">
          <h2 id="next-heading" className="text-2xl font-semibold leading-snug">{step.title}</h2>
          <p className="mt-2 leading-relaxed text-paper/85">{step.body}</p>
          {start.isError && <p role="alert" className="mt-2 text-sm font-semibold text-paper">{errorMessage(start.error)}</p>}
        </div>
        {step.action}
      </section>
      {inProgress && due > 0 && (
        <p className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-slate-700">
          {plural(due, 'review question')} {due === 1 ? 'is' : 'are'} due today.
          <button type="button" onClick={() => start.mutate(undefined)} disabled={start.isPending} className="min-h-9 font-semibold text-indigo-700 underline-offset-2 hover:underline">
            {start.isPending ? 'Starting…' : 'Start review'}
          </button>
        </p>
      )}
    </>
  )
}

/** A compact look at the review schedule and recent scores, so the page is not just lists. */
function StudyGlance({ attempts }: { attempts: Attempt[] }) {
  const review = useReviewSummary()
  const done = attempts.filter((attempt) => attempt.status === 'completed' && attempt.total > 0).slice(0, 5)
  const average = done.length
    ? Math.round((done.reduce((sum, attempt) => sum + (attempt.score ?? 0) / attempt.total, 0) / done.length) * 100)
    : null
  const tiles = [
    { label: 'Due today', value: review.data ? String(review.data.due) : '–' },
    { label: 'In review', value: review.data ? String(review.data.scheduled) : '–' },
    { label: 'Mastered', value: review.data ? String(review.data.mastered) : '–' },
    { label: done.length ? `Average of last ${plural(done.length, 'quiz', 'quizzes')}` : 'Average score', value: average === null ? '–' : `${average}%` },
  ]
  return (
    <section aria-label="Study at a glance" className="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
      <dl className="grid grid-cols-2 gap-3">
        {tiles.map((tile) => (
          <div key={tile.label} className={`${cardClass} flex flex-col justify-between gap-2 p-4`}>
            <dt className="text-sm text-slate-600">{tile.label}</dt>
            <dd className="text-3xl font-semibold tabular-nums text-ink">{tile.value}</dd>
          </div>
        ))}
      </dl>
      <div className={`${cardClass} p-5`}>
        {review.data ? (
          <>
            <WeekChart days={review.data.upcoming} />
            <p className="mt-3 text-xs leading-5 text-slate-600">
              Missed questions come back after 1, 3, 7, 16 and 35 days. <Link to="/practice" className="font-semibold text-indigo-700 underline-offset-2 hover:underline">Open practice</Link>
            </p>
          </>
        ) : (
          <Spinner label="Loading your review schedule" />
        )}
      </div>
    </section>
  )
}

function ListSection({ title, all, empty, children }: { title: string; all: { to: string; label: string }; empty: string; children: ReactNode[] }) {
  const id = `${title.toLowerCase().replace(/\s+/g, '-')}-heading`
  return (
    <section aria-labelledby={id}>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id={id} className="display-title text-2xl">{title}</h2>
        <Link to={all.to} className="text-sm font-semibold text-indigo-700 underline-offset-2 hover:underline">{all.label}</Link>
      </div>
      {children.length === 0 ? (
        <p className="border-y border-slate-200 py-6 text-sm text-slate-600">{empty}</p>
      ) : (
        <ul className="divide-y divide-slate-200 border-y border-slate-200">{children}</ul>
      )}
    </section>
  )
}

function Row({ to, title, meta, end, endNote }: { to: string; title: string; meta: string; end: string; endNote?: string }) {
  return (
    <li>
      <Link to={to} className="group flex min-h-16 items-center justify-between gap-4 px-1 py-3">
        <span className="min-w-0">
          <span className="block truncate font-medium group-hover:text-indigo-700">{title}</span>
          <span className="mt-0.5 block text-sm text-slate-600">{meta}</span>
        </span>
        <span className="shrink-0 text-sm font-semibold tabular-nums text-indigo-700">{end}{endNote && <span className="sr-only">{endNote}</span>}</span>
      </Link>
    </li>
  )
}
