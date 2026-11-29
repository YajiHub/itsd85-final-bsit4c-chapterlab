import { Link } from 'react-router-dom'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Spinner } from '../components/Spinner'
import { StudyIcon } from '../components/StudyIcon'
import { errorMessage } from '../lib/errors'
import { useReviewSummary, useStartReview } from '../lib/practice'
import { buttonClass } from '../lib/styles'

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
  const latest = overview.data?.attempts.data.find((attempt) => attempt.status !== 'completed')
  const latestPack = overview.data?.packs.data[0]
  return (
    <>
      <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="display-title text-4xl leading-tight sm:text-5xl">Your study space.</h1>
          <p className="mt-2 text-slate-600">Pick up where you left off or start a new chapter.</p>
        </div>
        <time dateTime={today.toISOString().slice(0, 10)} className="hidden text-sm text-slate-500 sm:block">{today.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}</time>
      </div>
      <section className="relative isolate overflow-hidden rounded-2xl bg-hero px-6 py-9 text-white sm:p-10">
        <div className="absolute -right-24 -top-36 -z-10 size-[29rem] rounded-full border border-paper/15" aria-hidden="true" />
        <div className="absolute -bottom-44 -right-8 -z-10 size-[28rem] rounded-full border border-paper/15" aria-hidden="true" />
        <div className="absolute -bottom-36 -right-40 -z-10 size-[25rem] rounded-full bg-indigo-600/40" aria-hidden="true" />
        <h2 className="display-title max-w-[33rem] text-3xl leading-tight text-white sm:text-4xl">Make your next chapter count.</h2>
        <p className="mt-4 max-w-[32rem] leading-relaxed text-paper/85">Turn your course material into clear explanations, source-linked questions, and focused practice.</p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/lessons/new" className="inline-flex min-h-11 items-center gap-3 rounded-lg bg-accent px-5 py-2.5 text-sm font-semibold text-on-accent transition-[filter] hover:brightness-105 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">
            Add study material <StudyIcon name="arrow" width={18} height={18} />
          </Link>
          <Link to="/lessons" className="inline-flex min-h-11 items-center rounded-lg border border-paper/30 px-4 py-2.5 text-sm text-white hover:bg-paper/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white">Go to lessons</Link>
        </div>
      </section>
      {overview.isPending && <Spinner label="Loading your study history" />}
      {overview.isError && (
        <p role="alert" className="mt-4 text-red-800">
          {errorMessage(overview.error, 'Could not load your study history.')}
        </p>
      )}
      {overview.data && (
        <>
          <div className="mt-6 grid grid-cols-3 divide-x divide-slate-200 border-y border-slate-200 py-4">
            {[
              { label: 'Lessons', number: overview.data.lessons.meta.total, href: '/lessons' },
              { label: 'Study packs', number: overview.data.packs.meta.total, href: '/packs' },
              { label: 'Quiz attempts', number: overview.data.attempts.meta.total, href: null },
            ].map(({ label, number, href }) => (
              <div key={label} className="px-2 text-center sm:px-6 sm:text-left">
                <p className="text-sm text-slate-600">{href ? <Link to={String(href)} className="hover:underline">{label}</Link> : label}</p>
                <p className="mt-1 text-3xl font-semibold tracking-tight sm:text-4xl">{number}</p>
              </div>
            ))}
          </div>
          <ReviewPrompt />
          {(latest || latestPack) && (
            <section className="surface mt-7 flex flex-wrap items-center justify-between gap-4 p-5 sm:p-6">
              <div className="min-w-0">
                <h2 className="text-sm font-medium text-slate-600">{latest ? 'Continue practice' : 'Most recent pack'}</h2>
                <p className="mt-1 truncate text-lg font-semibold">{latest?.packTitle ?? latestPack?.title}</p>
                {latest && <p className="mt-1 text-sm text-slate-500">{latest.total} questions</p>}
              </div>
              <Link to={latest ? `/practice/${latest.id}` : `/packs/${latestPack?.id}`} className={buttonClass('primary')}>{latest ? 'Resume' : 'Study now'} <span aria-hidden="true">→</span></Link>
            </section>
          )}
          <div className="mt-9 grid gap-8 lg:grid-cols-2">
          <section>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="display-title text-2xl">Recent study packs</h2>
              <Link to="/packs" className="text-sm font-semibold text-indigo-700 hover:underline">View all <span aria-hidden="true">→</span></Link>
            </div>
            {overview.data.packs.data.length === 0 && (
              <p className="surface p-6 text-sm text-slate-600">No packs yet. Generate one from a saved lesson.</p>
            )}
            <ul className="divide-y divide-slate-200 border-y border-slate-200">
              {overview.data.packs.data.slice(0, 5).map((pack) => (
                <li key={pack.id}>
                  <Link className="group flex min-h-16 items-center justify-between gap-4 px-1 py-3 hover:text-indigo-700" to={`/packs/${pack.id}`}>
                    <span className="flex min-w-0 items-center gap-3">
                      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-indigo-50 text-indigo-700"><StudyIcon name="lesson" /></span>
                      <span className="truncate font-medium">{pack.title}</span>
                    </span>
                    <span aria-hidden="true" className="text-slate-500 group-hover:text-indigo-700">→</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2 className="display-title mb-3 text-2xl">Recent practice</h2>
            {overview.data.attempts.data.length === 0 && (
              <p className="surface p-6 text-sm text-slate-600">Your quiz progress will appear here.</p>
            )}
            <ul className="divide-y divide-slate-200 border-y border-slate-200">
              {overview.data.attempts.data.slice(0, 5).map((attempt) => (
                <li key={attempt.id}>
                  <Link
                    className="flex min-h-16 items-center justify-between gap-4 px-1 py-3 hover:text-indigo-700"
                    to={
                      attempt.status === 'completed'
                        ? `/attempts/${attempt.id}`
                        : `/practice/${attempt.id}`
                    }
                  >
                    <span className="min-w-0 truncate font-medium">{attempt.packTitle}</span>
                    <span className="shrink-0 rounded-md bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700">{attempt.status === 'completed' ? `${attempt.score}/${attempt.total}` : 'Resume'}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
          </div>
        </>
      )}
    </>
  )
}

/** Shown only when spaced review has questions due: the most valuable thing to do next. */
function ReviewPrompt() {
  const review = useReviewSummary()
  const start = useStartReview()
  const due = review.data?.due ?? 0
  if (!due) return null
  return (
    <section aria-labelledby="due-heading" className="mt-7 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-teal-200 bg-teal-50 p-5 sm:p-6">
      <div className="min-w-0">
        <h2 id="due-heading" className="text-sm font-medium text-teal-900">Spaced review</h2>
        <p className="mt-1 text-lg font-semibold text-ink">{due} {due === 1 ? 'question is' : 'questions are'} due today</p>
        <p className="mt-1 text-sm text-slate-700">Questions you missed earlier, timed to come back just before you forget them.</p>
        {start.isError && <p role="alert" className="mt-2 text-sm text-red-700">{errorMessage(start.error)}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/practice" className="text-sm font-semibold text-teal-900 underline-offset-2 hover:underline">See schedule</Link>
        <button type="button" onClick={() => start.mutate(undefined)} disabled={start.isPending} className={buttonClass('primary')}>
          {start.isPending ? 'Starting…' : 'Start review'} <span aria-hidden="true">→</span>
        </button>
      </div>
    </section>
  )
}
