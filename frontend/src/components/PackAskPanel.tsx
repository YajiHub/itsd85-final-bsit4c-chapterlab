import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { errorMessage } from '../lib/errors'
import { cardClass, inputClass } from '../lib/styles'
import { Button } from './Button'
import { ListenButton } from './ListenButton'
import { SourcePassage } from './SourcePassage'

type MaterialAskOut = components['schemas']['MaterialAskOut']

type Exchange = {
  id: string
  question: string
  result: MaterialAskOut
}

const STARTER_PROMPTS = [
  'What important details did this pack leave out?',
  'Give me a real-life example from this reading',
  'Summarize the hardest part simply',
] as const

export function PackAskPanel({ packId, packTitle }: { packId: string; packTitle: string }) {
  const [open, setOpen] = useState(true)
  const [question, setQuestion] = useState('')
  const [history, setHistory] = useState<Exchange[]>([])

  const ask = useMutation({
    mutationFn: async (asked: string) => {
      const { data, error } = await api.POST('/api/v1/packs/{pack_id}/ask', {
        params: { path: { pack_id: packId } },
        body: { question: asked },
      })
      if (error || !data) throw error ?? new Error('Could not answer your question.')
      return { asked, data }
    },
    onSuccess: ({ asked, data }) => {
      setHistory((prev) => [
        ...prev,
        {
          id: `${Date.now()}-${prev.length}`,
          question: asked,
          result: data,
        },
      ])
      setQuestion('')
    },
  })

  function submitQuestion(raw: string) {
    const trimmed = raw.trim()
    if (!trimmed || ask.isPending) return
    setOpen(true)
    ask.mutate(trimmed)
  }

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    submitQuestion(question)
  }

  return (
    <section aria-labelledby="pack-ask-heading" className={`overflow-hidden ${cardClass}`}>
      <div className="flex items-start justify-between gap-3 px-5 py-5 sm:px-7 sm:py-6">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="pack-ask-heading" className="text-xl font-semibold text-ink">
              Ask about this study pack
            </h2>
            {history.length > 0 && (
              <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-medium text-teal-800">
                {history.length} {history.length === 1 ? 'answer' : 'answers'}
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Ask for extra details, clarifications, or anything from the source reading that wasn&apos;t covered in the guide.
          </p>
        </div>
        <button
          type="button"
          aria-expanded={open}
          aria-controls="pack-ask-body"
          onClick={() => setOpen((prev) => !prev)}
          className="inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
        >
          <span>{open ? 'Hide' : 'Show'}</span>
          <svg
            viewBox="0 0 20 20"
            fill="currentColor"
            aria-hidden="true"
            className={`size-4 transition-transform ${open ? 'rotate-180' : ''}`}
          >
            <path
              fillRule="evenodd"
              d="M5.23 7.21a.75.75 0 0 1 1.06.02L10 11.168l3.71-3.938a.75.75 0 1 1 1.08 1.04l-4.25 4.5a.75.75 0 0 1-1.08 0l-4.25-4.5a.75.75 0 0 1 .02-1.06Z"
              clipRule="evenodd"
            />
          </svg>
        </button>
      </div>

      {open && (
        <div id="pack-ask-body" className="space-y-4 border-t border-slate-200 px-5 py-5 sm:px-7 sm:py-6">
          <div className="flex flex-wrap gap-2" role="group" aria-label="Suggested questions">
            {STARTER_PROMPTS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                disabled={ask.isPending}
                onClick={() => submitQuestion(prompt)}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-left text-xs font-medium text-slate-700 transition-colors hover:border-teal-300 hover:bg-teal-50 hover:text-teal-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:opacity-50"
              >
                {prompt}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              aria-label="Question about this study pack"
              className={inputClass}
              value={question}
              maxLength={500}
              disabled={ask.isPending}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask a follow-up question grounded in this pack's reading…"
            />
            <Button type="submit" disabled={!question.trim() || ask.isPending} className="shrink-0">
              {ask.isPending ? 'Asking…' : 'Ask'}
            </Button>
          </form>

          {ask.isError && (
            <p role="alert" className="text-sm text-red-700">
              {errorMessage(ask.error, 'Could not answer your question.')}
            </p>
          )}

          {history.length > 0 && (
            <div className="space-y-4 pt-2" aria-live="polite">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Pack Q&amp;A history
                </h3>
                <button
                  type="button"
                  disabled={ask.isPending}
                  onClick={() => setHistory([])}
                  className="text-xs font-semibold text-slate-500 hover:text-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-50"
                >
                  Clear
                </button>
              </div>

              <ol className="space-y-4">
                {history.map((entry) => (
                  <li
                    key={entry.id}
                    className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/50 p-4 sm:p-5"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <p className="min-w-0 flex-1 text-sm font-semibold text-ink">
                        {entry.question}
                      </p>
                      <div className="flex flex-wrap items-center gap-2">
                        <ListenButton
                          title={`${packTitle} — Answer`}
                          text={entry.result.answer}
                          label="Listen"
                          compact
                          ariaLabel={`Listen to answer for: ${entry.question}`}
                        />
                        <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-medium text-teal-800">
                          {entry.result.provider} · {entry.result.model}
                        </span>
                      </div>
                    </div>

                    <p className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-800">
                      {entry.result.answer}
                    </p>

                    {entry.result.citations.length > 0 && (
                      <div className="space-y-2 border-t border-slate-200/80 pt-3">
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                          Verified citations ({entry.result.citations.length})
                        </p>
                        <ul className="space-y-2.5">
                          {entry.result.citations.map((citation, index) => (
                            <li
                              key={`${entry.id}-${citation.paragraphId}-${index}`}
                              className="rounded-xl border border-slate-200 bg-white p-3.5"
                            >
                              <p className="text-xs font-semibold text-teal-900">
                                {citation.sourceLabel ? `${citation.sourceLabel} · ` : ''}Paragraph{' '}
                                {citation.paragraphId}
                              </p>
                              <blockquote className="mt-1.5 border-l-2 border-teal-400 pl-3 text-sm italic text-slate-800">
                                “{citation.quote}”
                              </blockquote>
                              <details className="mt-2">
                                <summary className="cursor-pointer text-xs font-semibold text-indigo-700">
                                  Show source passage
                                </summary>
                                <div className="mt-2">
                                  <SourcePassage
                                    paragraphId={citation.paragraphId}
                                    passage={citation.passage}
                                    quote={citation.quote}
                                  />
                                </div>
                              </details>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
