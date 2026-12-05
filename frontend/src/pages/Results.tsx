import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { BackLink } from '../components/BackLink'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { KIND_LABEL, LETTERS, useAttempt } from '../lib/study'
import { buttonClass, linkClass } from '../lib/styles'
import { toast } from '../lib/toast'
import { Feedback } from './Workspace'

export default function Results() {
  const { attemptId = '' } = useParams()
  const attempt = useAttempt(attemptId)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [confirmDialog, confirm] = useConfirm()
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
  const deleteAttempt = useMutation({
    mutationFn: async () => {
      const { error } = await api.DELETE('/api/v1/attempts/{attempt_id}', {
        params: { path: { attempt_id: attemptId } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['attempts'] })
      toast({ tone: 'info', title: 'Session deleted' })
      navigate('/practice')
    },
    onError: (err) => {
      toast({ tone: 'error', title: 'Could not delete session', body: errorMessage(err) })
    },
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

  async function handleDelete() {
    const confirmed = await confirm({
      title: 'Delete this session?',
      body: `This will permanently remove "${data.packTitle}" and its saved answers.`,
      confirmLabel: 'Delete',
      tone: 'danger',
    })
    if (confirmed) deleteAttempt.mutate()
  }

  return (
    <div className="mx-auto max-w-4xl">
      {confirmDialog}
      {/* The finished quiz is not a place to go back to. */}
      <BackLink
        fallback={data.packId ? { to: `/packs/${data.packId}`, label: 'Study pack' } : { to: '/practice', label: 'Practice' }}
        skip={/^\/practice\/[^/]+$/}
        className="mb-2"
      />
      <PageHeader
        title={`${data.packTitle} results`}
        actions={
          <Button
            variant="danger"
            disabled={deleteAttempt.isPending}
            onClick={() => void handleDelete()}
          >
            {deleteAttempt.isPending ? 'Deleting…' : 'Delete'}
          </Button>
        }
      />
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
          <p className="self-center text-5xl font-semibold tabular-nums sm:text-right">
            {scorePercent}%<span className="sr-only"> correct</span>
          </p>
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
              Open study pack
            </Link>
          ) : (
            <Link className={linkClass} to="/practice">
              Go to practice
            </Link>
          )}
        </div>
        {retry.isError && (
          <p role="alert" className="px-5 pb-5 text-red-700 sm:px-8">
            {errorMessage(retry.error)}
          </p>
        )}
      </section>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">Answer review</h2>
        <nav aria-label="Jump to a question" className="flex flex-wrap gap-2">
          {data.items.map((item, index) => {
            const isPartial =
              item.answered &&
              !item.isCorrect &&
              item.scoreFraction !== null &&
              item.scoreFraction !== undefined &&
              item.scoreFraction > 0
            const state = !item.answered
              ? 'not answered'
              : item.isCorrect
                ? 'correct'
                : isPartial
                  ? `partial credit, ${Math.round((item.scoreFraction ?? 0) * 100)}%`
                  : 'missed'
            const tone = !item.answered
              ? 'border-slate-300 bg-surface text-slate-600'
              : item.isCorrect
                ? 'border-teal-200 bg-teal-50 text-teal-900'
                : isPartial
                  ? 'border-amber-300 bg-amber-50 text-amber-900'
                  : 'border-rose-300 bg-rose-50 text-rose-800'
            return (
              <a
                key={item.id}
                href={`#question-${index + 1}`}
                aria-label={`Question ${index + 1}, ${state}`}
                className={`grid size-9 place-items-center rounded-full border text-sm font-semibold tabular-nums focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${tone}`}
              >
                {index + 1}
              </a>
            )
          })}
        </nav>
      </div>
      <ol className="space-y-5">
        {data.items.map((item, index) => {
          const isRubricType =
            item.questionType === 'short_explanation' ||
            item.questionType === 'worked_problem' ||
            item.questionType === 'case_analysis'
          const showScoreBadge =
            (item.questionType === 'enumeration' || isRubricType) &&
            item.scoreFraction !== null &&
            item.scoreFraction !== undefined
          const isUncertain = Boolean(
            item.aiGradingUncertain || item.feedback?.aiGradingUncertain,
          )
          return (
          <li key={item.id} id={`question-${index + 1}`} className="scroll-mt-6 space-y-4 rounded-2xl border border-line bg-surface p-5 sm:p-6">
            <div className="min-w-0">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h3 className="text-lg font-semibold leading-snug">{item.prompt}</h3>
                <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                  {isUncertain && (
                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
                      AI grading uncertain
                    </span>
                  )}
                  {showScoreBadge && (
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold tabular-nums ${
                        item.isCorrect
                          ? 'bg-teal-100 text-teal-900'
                          : (item.scoreFraction ?? 0) > 0
                            ? 'bg-amber-100 text-amber-900'
                            : 'bg-rose-100 text-rose-900'
                      }`}
                    >
                      {Math.round((item.scoreFraction ?? 0) * 100)}%
                    </span>
                  )}
                </div>
              </div>
              <p className="mt-1 text-sm text-slate-600">
                Question {index + 1}
                {item.kind && ` · ${KIND_LABEL[item.kind]}`}
                {!isRubricType && ' · '}
                {isRubricType
                  ? item.chosenText == null
                    ? ' · Not answered'
                    : ''
                  : item.questionType === 'enumeration'
                    ? item.chosenItems?.length
                      ? `Your items: ${item.chosenItems.join(', ')}`
                      : 'Not answered'
                    : item.chosenText != null
                      ? `Your answer: ${item.chosenText}`
                      : item.chosenChoice === null || item.chosenChoice === undefined
                        ? 'Not answered'
                        : `Your answer: ${LETTERS[item.chosenChoice]}, ${item.choices[item.chosenChoice]}`}
              </p>
              {isRubricType && item.chosenText != null && (
                <div className="mt-2.5 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-sm text-slate-800">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Your response
                  </p>
                  <p className="mt-1 whitespace-pre-wrap break-words leading-6">{item.chosenText}</p>
                </div>
              )}
            </div>
            <Feedback item={item} />
          </li>
          )
        })}
      </ol>
    </div>
  )
}
