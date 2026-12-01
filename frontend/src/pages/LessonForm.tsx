import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BackLink } from '../components/BackLink'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { Field } from '../components/Field'
import { LoadError } from '../components/LoadError'
import { MaterialDropzone, MaterialQueue, useMaterialQueue } from '../components/MaterialUploader'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage, fieldErrors, type FieldErrors } from '../lib/errors'
import { useLesson } from '../lib/lessons'
import { STUDY_STYLES } from '../lib/study'
import { cardClass, inputClass, linkClass } from '../lib/styles'
import { toast } from '../lib/toast'

const TITLE_MAX = 160
export const NOTES_MAX = 20000

type Style = (typeof STUDY_STYLES)[number]['value']
type Values = { title: string; notes: string; studyStyle: Style }

export default function LessonForm() {
  const { lessonId } = useParams()
  if (!lessonId) return <LessonEditor initial={{ title: '', notes: '', studyStyle: 'auto' }} />
  return <EditLesson lessonId={lessonId} />
}

function EditLesson({ lessonId }: { lessonId: string }) {
  const lesson = useLesson(lessonId)
  if (lesson.isPending) return <Spinner label="Loading lesson…" />
  if (lesson.isError)
    return <LoadError error={lesson.error} thing="Lesson" onRetry={() => lesson.refetch()} back={{ to: '/lessons', label: 'Back to lessons' }} />
  return <LessonEditor lessonId={lessonId} initial={{ title: lesson.data.title, notes: lesson.data.notes, studyStyle: lesson.data.studyStyle ?? 'auto' }} />
}

function validate({ title, notes }: Values): FieldErrors {
  const errors: FieldErrors = {}
  if (!title.trim()) errors.title = 'Enter a title, for example "Week 3: Offer and acceptance".'
  else if (title.length > TITLE_MAX) errors.title = `Keep the title to ${TITLE_MAX} characters or fewer.`
  if (notes.length > NOTES_MAX)
    errors.notes = `Notes are limited to ${NOTES_MAX.toLocaleString()} characters. Add long readings as files instead.`
  return errors
}

function LessonEditor({ lessonId, initial }: { lessonId?: string; initial: Values }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [values, setValues] = useState(initial)
  const [clientErrors, setClientErrors] = useState<FieldErrors>({})
  const queue = useMaterialQueue()
  const [stage, setStage] = useState<'idle' | 'saving' | 'uploading'>('idle')

  const save = useMutation({
    mutationFn: async (body: Values) => {
      const { data, error } = lessonId
        ? await api.PUT('/api/v1/lessons/{lesson_id}', { params: { path: { lesson_id: lessonId } }, body })
        : await api.POST('/api/v1/lessons', { body })
      if (error || !data) throw error
      return data
    },
  })

  const serverErrors = save.isError ? fieldErrors(save.error) : {}
  const errors = { ...serverErrors, ...clientErrors }
  const readyFiles = queue.items.filter((i) => i.status === 'ready').length
  const isNew = !lessonId

  function set<K extends keyof Values>(field: K, value: Values[K]) {
    setValues((v) => ({ ...v, [field]: value }))
    if (clientErrors[field])
      setClientErrors((prev) => {
        const next = { ...prev }
        delete next[field]
        return next
      })
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    const found = validate(values)
    // A title alone is enough: the lesson page then offers to find open access sources.
    setClientErrors(found)
    if (Object.keys(found).length) {
      document.getElementById(Object.keys(found)[0])?.focus()
      return
    }
    setStage('saving')
    try {
      const lesson = await save.mutateAsync({ title: values.title.trim(), notes: values.notes, studyStyle: values.studyStyle })
      if (isNew && readyFiles) {
        setStage('uploading')
        const ok = await queue.uploadAll(lesson.id)
        if (!ok) toast({ tone: 'error', title: 'Some files were not saved', body: 'Open the lesson to add them again.' })
      }
      await queryClient.invalidateQueries({ queryKey: ['lessons'] })
      toast({ tone: 'success', title: isNew ? 'Lesson created' : 'Lesson saved', body: lesson.title })
      navigate(`/lessons/${lesson.id}`)
    } catch {
      setStage('idle')
    }
  }

  const busy = stage !== 'idle' || queue.busy
  const hasFieldErrors = Object.keys(serverErrors).length > 0

  return (
    <>
      {lessonId && (
        <BackLink fallback={{ to: `/lessons/${lessonId}`, label: 'Lesson' }} className="mb-2" />
      )}
      <PageHeader title={isNew ? 'New lesson' : 'Edit lesson'} />
      <p className="mb-6 max-w-2xl text-sm leading-relaxed text-slate-600">
        {isNew
          ? 'A lesson is one chapter or topic. Add every reading for it: long PDFs are fine. ChapterLab splits big material into study parts you can practise one at a time. No files yet? Create the lesson with just a title and find open access sources on the next page.'
          : 'Change the title or your own notes. Add or remove files on the lesson page.'}
      </p>
      <form onSubmit={submit} noValidate className={`grid items-start gap-6 ${isNew ? 'lg:grid-cols-[minmax(0,1fr)_minmax(300px,400px)]' : 'max-w-3xl'}`}>
        <div className={`space-y-5 p-5 sm:p-7 ${cardClass}`}>
          {save.isError && !hasFieldErrors && (
            <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
              {errorMessage(save.error, 'Could not save the lesson.')}
            </p>
          )}
          <Field id="title" label="Title" error={errors.title} hint={`${values.title.length} / ${TITLE_MAX} characters`}>
            {(aria) => (
              <input
                {...aria}
                type="text"
                required
                maxLength={TITLE_MAX}
                autoFocus={isNew}
                value={values.title}
                onChange={(e) => set('title', e.target.value)}
                placeholder="Week 3: Offer and acceptance"
                className={inputClass}
              />
            )}
          </Field>
          <Field
            id="studyStyle"
            label="Study style"
            error={errors.studyStyle}
            hint={STUDY_STYLES.find((s) => s.value === values.studyStyle)?.hint}
          >
            {(aria) => (
              <select
                {...aria}
                value={values.studyStyle}
                onChange={(e) => set('studyStyle', e.target.value as Style)}
                className={inputClass}
              >
                {STUDY_STYLES.map((style) => (
                  <option key={style.value} value={style.value}>
                    {style.label}
                  </option>
                ))}
              </select>
            )}
          </Field>
          <Field
            id="notes"
            label="Your notes (optional)"
            error={errors.notes}
            hint={
              <span className={values.notes.length > NOTES_MAX ? 'font-medium text-red-700' : undefined}>
                {values.notes.length.toLocaleString()} / {NOTES_MAX.toLocaleString()} characters · separate ideas with a blank line
              </span>
            }
          >
            {(aria) => (
              <textarea
                {...aria}
                rows={isNew ? 10 : 16}
                value={values.notes}
                onChange={(e) => set('notes', e.target.value)}
                placeholder="Lecture notes, case briefs or key points in your own words…"
                className={`${inputClass} min-h-48 resize-y text-sm leading-relaxed`}
              />
            )}
          </Field>
          <div className="flex flex-wrap items-center gap-4 border-t border-slate-200 pt-5">
            <Button type="submit" disabled={busy}>
              {stage === 'saving' ? 'Saving…' : stage === 'uploading' ? 'Saving files…' : isNew ? (readyFiles ? `Create lesson with ${readyFiles} file${readyFiles > 1 ? 's' : ''}` : 'Create lesson') : 'Save changes'}
            </Button>
            <Link to={lessonId ? `/lessons/${lessonId}` : '/lessons'} className={linkClass}>
              Cancel
            </Link>
            {queue.busy && stage === 'idle' && <span className="text-sm text-slate-600">Wait for files to finish reading…</span>}
          </div>
        </div>
        {isNew && (
          <aside className={`order-first space-y-4 p-5 sm:p-6 lg:order-last ${cardClass}`} aria-labelledby="materials-heading">
            <div>
              <h2 id="materials-heading" className="font-semibold text-ink">Materials (PDF, DOCX, scans)</h2>
              <p className="mt-1 text-sm text-slate-600">
                Upload readings here — files are read on your device and only their text is saved. No files yet? Create with a title and use <strong>Find sources</strong> on the next page to search open-access papers.
              </p>
            </div>
            <MaterialDropzone onFiles={queue.addFiles} disabled={stage !== 'idle'} />
            <MaterialQueue items={queue.items} onRemove={queue.remove} />
          </aside>
        )}
      </form>
    </>
  )
}
