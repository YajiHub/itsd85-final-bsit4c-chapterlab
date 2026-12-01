import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { errorMessage } from '../lib/errors'
import { cardClass, inputClass } from '../lib/styles'
import { Button } from './Button'
import { SourcePassage } from './SourcePassage'

type MaterialAskOut = components['schemas']['MaterialAskOut']

export function MaterialAskPanel({
  lessonId,
  materials,
}: {
  lessonId: string
  materials: { id: string; name: string }[]
}) {
  const [materialId, setMaterialId] = useState('')
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<MaterialAskOut | null>(null)

  const ask = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/lessons/{lesson_id}/ask', {
        params: { path: { lesson_id: lessonId } },
        body: {
          question: question.trim(),
          materialId: materialId || null,
        },
      })
      if (error || !data) throw error ?? new Error('Could not answer your question.')
      return data
    },
    onSuccess: (data) => setResult(data),
  })

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    if (!question.trim() || ask.isPending) return
    ask.mutate()
  }

  return (
    <section aria-labelledby="material-ask-heading" className={`p-5 sm:p-6 ${cardClass}`}>
      <div className="mb-4">
        <h2 id="material-ask-heading" className="text-lg font-semibold text-ink">
          Ask about this material
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Get a grounded answer with verbatim citations from your lesson notes or uploaded readings.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        {materials.length > 0 && (
          <label className="block text-sm font-medium text-slate-700">
            Scope
            <select
              aria-label="Material scope"
              className={`mt-1 ${inputClass}`}
              value={materialId}
              disabled={ask.isPending}
              onChange={(event) => setMaterialId(event.target.value)}
            >
              <option value="">All lesson materials</option>
              {materials.map((material) => (
                <option key={material.id} value={material.id}>
                  {material.name}
                </option>
              ))}
            </select>
          </label>
        )}

        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            type="text"
            aria-label="Question about this material"
            className={inputClass}
            value={question}
            maxLength={500}
            disabled={ask.isPending}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask a question about these notes or readings…"
          />
          <Button type="submit" disabled={!question.trim() || ask.isPending} className="shrink-0">
            {ask.isPending ? 'Asking…' : 'Ask'}
          </Button>
        </div>
      </form>

      {ask.isError && (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {errorMessage(ask.error, 'Could not answer your question.')}
        </p>
      )}

      {result && (
        <div className="mt-5 space-y-4 border-t border-slate-200 pt-5" aria-live="polite">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-ink">Grounded answer</h3>
            <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-medium text-teal-800">
              {result.provider} · {result.model}
            </span>
          </div>

          <p className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-800">
            {result.answer}
          </p>

          {result.citations.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Verified citations ({result.citations.length})
              </h4>
              <ul className="space-y-3">
                {result.citations.map((citation, index) => (
                  <li
                    key={`${citation.paragraphId}-${index}`}
                    className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5"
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
        </div>
      )}
    </section>
  )
}
