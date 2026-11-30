import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { KIND_LABEL, LETTERS, useAttempt } from '../lib/study'
import { buttonClass, linkClass } from '../lib/styles'
import { Feedback } from './Workspace'

export default function Results() {
  const { attemptId = '' } = useParams()
  const attempt = useAttempt(attemptId)
  const navigate = useNavigate()
  const retry = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/attempts/{attempt_id}/retry', {
        params: { path: { attempt_id: attemptId } },
      })
      if (error || !data) throw error ?? new Error('Could not start a retry.')
      return data
    },
    onSuccess: (data) => navigate(`/practice/${data.id}`),
  })
  if (attempt.isPending) return <Spinner label="Loading results…" />
  if (attempt.isError)
    return (
      <LoadError
        error={attempt.error}
        thing="Attempt results"
        onRetry={() => attempt.refetch()}
        back={{ to: '/packs', label: 'Back to packs' }}
      />
    )
  const data = attempt.data
  const answered = data.items.filter((item) => item.answered).length
  const scorePercent = Math.round(data.score / Math.max(data.total, 1) * 100)
  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title={`${data.packTitle} results`} />
      <section className="mb-7 overflow-hidden rounded-2xl border border-slate-200 bg-white">
        <div className="grid gap-6 bg-panel p-6 text-white sm:grid-cols-[minmax(0,1fr)_auto] sm:p-8">
          <div className="min-w-0">
            <p className="text-sm font-medium text-paper/80">
              {data.status !== 'completed' ? 'In progress' : data.mode === 'exam' ? 'Exam submitted' : data.mode === 'review' ? 'Review complete' : 'Practice complete'}
            </p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">
              {data.score} / {data.total} correct
            </h2>
            <p className="mt-3 max-w-prose text-sm leading-6 text-paper/85">
              {data.status !== 'completed'
                ? 'Finish the remaining questions to complete this attempt.'
                : data.score < data.total
                  ? 'Missed questions come back in spaced review tomorrow. Read the explanations and source passages below.'
                  : 'Read the explanations and source passages below.'}
            </p>
          </div>
          <div className="flex items-center gap-3 self-center rounded-xl bg-paper/10 p-4 sm:block sm:min-w-28 sm:text-center">
            <p className="text-4xl font-semibold tabular-nums">{scorePercent}%</p>
            <p className="mt-1 text-xs text-paper/80">Of total correct</p>
          </div>
          <div className="sm:col-span-2">
            <div className="mb-2 flex justify-between text-sm text-paper/85"><span>{answered} of {data.total} answered</span><span>{data.score} correct</span></div>
            <div className="flex h-2 overflow-hidden rounded-full bg-paper/20" role="progressbar" aria-label="Questions answered" aria-valuemin={0} aria-valuemax={data.total} aria-valuenow={answered}>
              <div className="bg-teal-300" style={{ width: `${data.score / Math.max(data.total, 1) * 100}%` }} />
              <div className="bg-rose-300" style={{ width: `${(answered - data.score) / Math.max(data.total, 1) * 100}%` }} />
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-3 p-5 sm:px-8">
          {data.status === 'in_progress' ? (
            <Link className={buttonClass()} to={`/practice/${data.id}`}>
              Continue practice
            </Link>
          ) : data.score < data.total ? (
            <Button disabled={retry.isPending} onClick={() => retry.mutate()}>
              {retry.isPending ? 'Starting…' : 'Retry missed questions'}
            </Button>
          ) : (
            <p className="text-emerald-800">You answered every question correctly.</p>
          )}
          {data.packId ? (
            <Link className={linkClass} to={`/packs/${data.packId}`}>
              Back to chapter review
            </Link>
          ) : (
            <Link className={linkClass} to="/practice">
              Back to practice
            </Link>
          )}
        </div>
        {retry.isError && (
          <p role="alert" className="px-5 pb-5 text-red-700 sm:px-8">
            {errorMessage(retry.error)}
          </p>
        )}
      </section>
      <h2 className="mb-4 text-xl font-semibold">Answer review</h2>
      <ol className="space-y-5">
        {data.items.map((item, index) => (
          <li key={item.id} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
            <div className="flex items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-sm font-semibold tabular-nums text-slate-700" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
              <div className="min-w-0 pt-1">
                {item.kind && <p className="text-xs font-semibold text-teal-800">{KIND_LABEL[item.kind]}</p>}
                <h3 className="text-lg font-semibold leading-snug">{item.prompt}</h3>
              </div>
            </div>
            <p className="text-sm text-slate-600">
              {item.chosenChoice === null || item.chosenChoice === undefined
                ? 'Not answered'
                : `Your answer: ${LETTERS[item.chosenChoice]}. ${item.choices[item.chosenChoice]}`}
            </p>
            <Feedback item={item} />
          </li>
        ))}
      </ol>
    </div>
  )
}
