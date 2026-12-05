import { useMutation, useQueryClient } from '@tanstack/react-query'
import { BackLink } from '../components/BackLink'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { Button } from '../components/Button'
import { LoadError } from '../components/LoadError'
import { SectionEditor } from '../components/SectionEditor'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage, errorsUnder } from '../lib/errors'
import { KIND_LABEL, LETTERS, usePack, type Pack, type QuestionKind } from '../lib/study'
import { inputClass, linkClass } from '../lib/styles'

type PackInput = components['schemas']['PackInput']

export default function PackEditor() {
  const { packId = '' } = useParams()
  const pack = usePack(packId)
  if (pack.isPending) return <Spinner label="Loading study pack…" />
  if (pack.isError)
    return (
      <LoadError
        error={pack.error}
        thing="Study pack"
        onRetry={() => pack.refetch()}
        back={{ to: '/packs', label: 'Back to packs' }}
      />
    )
  return <Editor key={packId} pack={pack.data} />
}

function Editor({ pack }: { pack: Pack }) {
  const [values, setValues] = useState<PackInput>({
    title: pack.title,
    guide: pack.guide,
    comparison: pack.comparison,
    sections: pack.sections,
    questions: pack.questions.map(
      ({
        prompt,
        choices,
        acceptedAnswers,
        correctChoice,
        explanation,
        paragraphId,
        quote,
        kind,
        conceptId,
        dimension,
        questionType,
        interactiveData,
      }) => ({
        kind,
        conceptId,
        dimension,
        questionType,
        interactiveData,
        prompt,
        choices,
        acceptedAnswers,
        correctChoice,
        explanation,
        paragraphId,
        quote,
      }),
    ),
  })
  const navigate = useNavigate()
  const cache = useQueryClient()
  const save = useMutation({
    mutationFn: async () => {
      const { error, data } = await api.PUT('/api/v1/packs/{pack_id}', {
        params: { path: { pack_id: pack.id } },
        body: values,
      })
      if (error || !data) throw error ?? new Error('Could not save the pack.')
      return data
    },
    onSuccess: async (data) => {
      cache.setQueryData(['packs', 'detail', pack.id], data)
      await cache.invalidateQueries({ queryKey: ['packs'] })
      navigate(`/packs/${pack.id}`)
    },
  })
  function question(
    index: number,
    field: keyof PackInput['questions'][number],
    value: string | number | string[] | null,
  ) {
    setValues((previous) => ({
      ...previous,
      questions: previous.questions.map((item, i) =>
        i === index ? { ...item, [field]: value } : item,
      ),
    }))
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }
  return (
    <div className="mx-auto max-w-4xl">
      <BackLink fallback={{ to: `/packs/${pack.id}`, label: 'Study pack' }} className="mb-2" />
      <PageHeader title="Edit study pack" />
      <p className="mb-6 max-w-prose text-sm leading-6 text-slate-600">
        Changes apply to future practice sessions. Questions and explanations should match the saved
        source passages.
      </p>
      <form onSubmit={submit} className="space-y-6">
        {save.isError && (
          <p role="alert" className="rounded-md bg-red-50 p-3 text-red-800">
            {errorMessage(save.error)}
          </p>
        )}
        <label className="block rounded-2xl border border-slate-200 bg-white p-5 font-semibold sm:p-6">
          Title
          <input
            className={`${inputClass} mt-2`}
            required
            maxLength={160}
            value={values.title}
            onChange={(event) => setValues({ ...values, title: event.target.value })}
          />
        </label>
        {(values.sections ? (['guide'] as const) : (['guide', 'comparison'] as const)).map((section) => (
          <section
            key={section}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6"
          >
            <h2 className="border-b border-slate-200 pb-4 text-lg font-semibold">
              {section === 'guide' ? 'Concept guide' : 'Comparison'}
            </h2>
            {(values[section] ?? []).map((concept, index) => (
              <fieldset key={index} className="space-y-3 rounded-xl bg-slate-50 p-4">
                <legend className="sr-only">
                  {section} entry {index + 1}
                </legend>
                <label className="block text-sm">
                  Concept
                  <input
                    className={inputClass}
                    required
                    value={concept.label}
                    onChange={(event) =>
                      setValues({
                        ...values,
                        [section]: values[section]!.map((item, i) =>
                          i === index ? { ...item, label: event.target.value } : item,
                        ),
                      })
                    }
                  />
                </label>
                <label className="block text-sm">
                  Description
                  <textarea
                    className={inputClass}
                    rows={3}
                    required
                    value={concept.description}
                    onChange={(event) =>
                      setValues({
                        ...values,
                        [section]: values[section]!.map((item, i) =>
                          i === index ? { ...item, description: event.target.value } : item,
                        ),
                      })
                    }
                  />
                </label>
              </fieldset>
            ))}
          </section>
        ))}
        {values.sections && (
          <>
            <h2 className="pt-2 text-xl font-semibold">Study tables</h2>
            {values.sections.map((section, index) => (
              <SectionEditor
                key={index}
                section={section}
                index={index}
                errors={save.isError ? errorsUnder(save.error, `sections.${index}`) : []}
                canRemove={values.sections!.length > 2}
                onChange={(next) =>
                  setValues((previous) => ({
                    ...previous,
                    sections: previous.sections!.map((item, i) => (i === index ? next : item)),
                  }))
                }
                onRemove={() =>
                  setValues((previous) => ({
                    ...previous,
                    sections: previous.sections!.filter((_, i) => i !== index),
                  }))
                }
              />
            ))}
          </>
        )}
        <h2 className="pt-2 text-xl font-semibold">Practice questions</h2>
        {values.questions.map((item, index) => (
          <fieldset
            key={pack.questions[index].id}
            className="min-w-0 space-y-4 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6"
          >
            <legend className="rounded-lg bg-teal-50 px-3 py-1.5 text-sm font-semibold text-teal-900">Question {index + 1}</legend>
            <label className="block text-sm">
              Question
              <textarea
                className={inputClass}
                required
                rows={3}
                value={item.prompt}
                onChange={(event) => question(index, 'prompt', event.target.value)}
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
            {item.choices.length === 0 && <div className="space-y-2 sm:col-span-2">
              {(item.acceptedAnswers ?? []).map((accepted, option) => (
                <div key={option} className="flex items-end gap-2">
                  <label className="block flex-1 text-sm">Accepted answer {option + 1}
                    <input className={inputClass} required maxLength={300} value={accepted} onChange={(event) => question(index, 'acceptedAnswers', (item.acceptedAnswers ?? []).map((old, i) => i === option ? event.target.value : old))} />
                  </label>
                  {(item.acceptedAnswers?.length ?? 0) > 1 && <Button type="button" variant="secondary" onClick={() => question(index, 'acceptedAnswers', (item.acceptedAnswers ?? []).filter((_, i) => i !== option))}>Remove</Button>}
                </div>
              ))}
              {(item.acceptedAnswers?.length ?? 0) < 5 && <Button type="button" variant="secondary" onClick={() => question(index, 'acceptedAnswers', [...(item.acceptedAnswers ?? []), ''])}>Add alternate answer</Button>}
            </div>}
            {item.choices.map((choice, option) => (
              <label key={option} className="block text-sm">
                Choice {LETTERS[option]}
                <input
                  className={inputClass}
                  required
                  value={choice}
                  readOnly={item.choices.length === 2}
                  onChange={(event) =>
                    question(
                      index,
                      'choices',
                      item.choices.map((old, i) => (i === option ? event.target.value : old)),
                    )
                  }
                />
              </label>
            ))}
            </div>
            <label className="block text-sm">
              Question type
              <select
                className={inputClass}
                value={item.kind ?? ''}
                onChange={(event) => question(index, 'kind', event.target.value || null)}
              >
                <option value="">Not set</option>
                {(Object.keys(KIND_LABEL) as QuestionKind[]).map((kind) => (
                  <option key={kind} value={kind}>
                    {KIND_LABEL[kind]}
                  </option>
                ))}
              </select>
            </label>
            {item.choices.length > 0 && <label className="block text-sm">
              Correct answer
              <select
                className={inputClass}
                value={item.correctChoice}
                onChange={(event) => question(index, 'correctChoice', Number(event.target.value))}
              >
                {item.choices.map((choice, option) => (
                  <option key={option} value={option}>
                    {item.choices.length === 2 ? choice : LETTERS[option]}
                  </option>
                ))}
              </select>
            </label>}
            <label className="block text-sm">
              Explanation
              <textarea
                className={inputClass}
                required
                rows={3}
                value={item.explanation}
                onChange={(event) => question(index, 'explanation', event.target.value)}
              />
            </label>
            <label className="block text-sm">
              Source paragraph
              <select
                className={inputClass}
                value={item.paragraphId}
                onChange={(event) => question(index, 'paragraphId', Number(event.target.value))}
              >
                {pack.sourceParagraphs.map((paragraph) => (
                  <option key={paragraph.id} value={paragraph.id}>
                    Paragraph {paragraph.id}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Exact supporting quote
              <textarea
                className={inputClass}
                required
                rows={2}
                value={item.quote}
                onChange={(event) => question(index, 'quote', event.target.value)}
              />
            </label>
            <details className="rounded-xl bg-slate-50 p-4 text-sm">
              <summary className="cursor-pointer text-indigo-700">Read saved source</summary>
              <p className="mt-2 whitespace-pre-wrap break-words leading-6">
                {pack.sourceParagraphs.find((paragraph) => paragraph.id === item.paragraphId)?.text}
              </p>
            </details>
          </fieldset>
        ))}
        <div className="sticky bottom-0 z-10 flex flex-wrap items-center justify-end gap-4 rounded-t-xl border border-slate-200 bg-surface/95 p-4 shadow-sm backdrop-blur sm:bottom-3 sm:rounded-xl">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? 'Saving…' : 'Save changes'}
          </Button>
          <Link className={linkClass} to={`/packs/${pack.id}`}>
            Cancel
          </Link>
        </div>
      </form>
    </div>
  )
}
