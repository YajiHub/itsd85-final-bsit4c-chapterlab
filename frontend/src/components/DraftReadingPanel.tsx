import { useMutation } from '@tanstack/react-query'
import { useId, useState, type FormEvent } from 'react'
import { api, apiError } from '../api/client'
import { errorMessage } from '../lib/errors'
import { cardClass, inputClass } from '../lib/styles'
import { toast } from '../lib/toast'
import { Button } from './Button'

export function DraftReadingPanel({
  lessonId,
  defaultTopic,
  onCreated,
}: {
  lessonId: string
  defaultTopic: string
  onCreated: () => void
}) {
  const headingId = useId()
  const topicId = useId()
  const focusId = useId()
  const [topic, setTopic] = useState(defaultTopic)
  const [focus, setFocus] = useState('')

  const draft = useMutation({
    mutationFn: async () => {
      const trimmedTopic = topic.trim()
      const trimmedFocus = focus.trim()
      const { data, error, response } = await api.POST('/api/v1/lessons/{lesson_id}/draft-reading', {
        params: { path: { lesson_id: lessonId } },
        body: {
          topic: trimmedTopic,
          focus: trimmedFocus || undefined,
        },
      })
      if (error || !data) throw { ...apiError(error), status: response.status }
      return data
    },
    onSuccess: (data) => {
      setFocus('')
      onCreated()
      toast({ tone: 'success', title: 'Study reading added', body: data.name })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!topic.trim() || draft.isPending) return
    draft.mutate()
  }

  return (
    <section aria-labelledby={headingId} className={`p-5 sm:p-6 ${cardClass}`}>
      <h2 id={headingId} className="text-lg font-semibold text-ink">
        Draft a topic reading (AI)
      </h2>
      <p className="mt-1 text-sm text-slate-600">
        Don&apos;t have a textbook PDF? Tell ChapterLab the subject and what subtopics to cover — it writes a structured study reading you can immediately turn into cited study packs.
      </p>

      <form onSubmit={submit} className="mt-4 space-y-3">
        <div>
          <label htmlFor={topicId} className="mb-1 block text-sm font-medium text-ink">
            Topic
          </label>
          <input
            id={topicId}
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            maxLength={200}
            required
            disabled={draft.isPending}
            className={inputClass}
          />
        </div>

        <div>
          <label htmlFor={focusId} className="mb-1 block text-sm font-medium text-ink">
            Focus areas (optional)
          </label>
          <input
            id={focusId}
            type="text"
            value={focus}
            onChange={(e) => setFocus(e.target.value)}
            placeholder="e.g. Probability, truth tables, logic, and set theory"
            maxLength={500}
            disabled={draft.isPending}
            className={inputClass}
          />
        </div>

        <Button type="submit" disabled={!topic.trim() || draft.isPending}>
          {draft.isPending ? 'Drafting…' : 'Create study reading'}
        </Button>
      </form>

      <div className="mt-4" aria-live="polite">
        {draft.isPending && (
          <div>
            <p className="text-sm text-slate-700">Drafting study reading… Usually takes 15 to 45 seconds.</p>
            <div className="progress-indeterminate mt-2 h-1.5 rounded-full bg-slate-200" aria-hidden="true" />
          </div>
        )}
        {draft.isError && (
          <p role="alert" className="text-sm text-red-700">
            {errorMessage(draft.error, 'Could not draft the study reading. Try again later.')}
          </p>
        )}
      </div>
    </section>
  )
}
