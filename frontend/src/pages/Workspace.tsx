import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BackLink } from '../components/BackLink'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, apiError } from '../api/client'
import type { components } from '../api/schema'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { ListenButton, TeacherLectureButton } from '../components/ListenButton'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { PackAskPanel } from '../components/PackAskPanel'
import { MindMap } from '../components/MindMap'
import { ReadingLink } from '../components/ReadingLink'
import { SectionTable } from '../components/SectionTable'
import { SourcePassage } from '../components/SourcePassage'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import {
  attemptKey,
  dateFmt,
  DIMENSION_LABEL,
  DOMAIN_LABEL,
  isWorked,
  KIND_LABEL,
  LETTERS,
  WORKED_NOTE,
  useAttempt,
  usePack,
  type AttemptItem,
  type KnowledgeBlueprint,
  type Pack,
} from '../lib/study'
import { reviewKey } from '../lib/practice'
import { buttonClass, inputClass, linkClass } from '../lib/styles'
import { toast } from '../lib/toast'
import { SourceCredit } from '../components/SourceCredit'

export default function Workspace() {
  const { packId, attemptId } = useParams()
  return attemptId ? <Practice attemptId={attemptId} /> : <Review packId={packId ?? ''} />
}

function Review({ packId }: { packId: string }) {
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
  return <StudyPack key={packId} pack={pack.data} />
}

function buildGuideSpeechText(pack: Pack): string {
  const parts: string[] = [pack.title]
  if (pack.guide.length > 0) {
    parts.push(
      'Key concepts. ' +
        pack.guide.map((c) => `${c.label}. ${c.description}`).join(' '),
    )
  }
  if (pack.sections?.length) {
    for (const sec of pack.sections) {
      const heading = sec.heading?.trim()
      const rows = (sec.rows ?? [])
        .map((row) =>
          sec.columns?.length && row.length === sec.columns.length
            ? sec.columns.map((col, i) => `${col}: ${row[i]}`).join(', ')
            : row.join(', '),
        )
        .join('. ')
      const block = [heading, rows].filter(Boolean).join('. ')
      if (block) parts.push(block)
    }
  } else if (pack.comparison?.length) {
    parts.push(
      'Comparisons. ' +
        pack.comparison.map((c) => `${c.label}. ${c.description}`).join(' '),
    )
  }
  return parts.join('\n\n')
}

function buildRapidRevisionSpeechText(pack: Pack, blueprint: KnowledgeBlueprint): string {
  const parts: string[] = [`${pack.title}. Rapid revision sheet.`]
  if (blueprint.overview?.trim()) {
    parts.push(`Overview. ${blueprint.overview.trim()}`)
  }
  const enumerations = (blueprint.concepts ?? []).flatMap((c) => c.enumerations ?? [])
  if (enumerations.length > 0) {
    parts.push(
      'Must-memorize lists. ' +
        enumerations.map((en) => `${en.title}: ${en.items.join(', ')}.`).join(' '),
    )
  }
  if (blueprint.rapidRevision?.length) {
    parts.push('Rapid revision takeaways. ' + blueprint.rapidRevision.join(' '))
  }
  if (pack.guide.length > 0) {
    parts.push(
      'Key terms. ' + pack.guide.map((c) => `${c.label}. ${c.description}`).join(' '),
    )
  }
  return parts.join('\n\n')
}

type RecallCheckpoint = NonNullable<KnowledgeBlueprint['checkpoints']>[number]

function RecallCheckpointCard({
  packTitle,
  checkpoint,
  index,
}: {
  packTitle: string
  checkpoint: RecallCheckpoint
  index: number
}) {
  const [showHint, setShowHint] = useState(false)
  const [showAnswer, setShowAnswer] = useState(false)
  const speechText = showAnswer
    ? `${checkpoint.question} Answer: ${checkpoint.answer}`
    : checkpoint.question

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-900">
            Checkpoint {index + 1}
          </span>
          {checkpoint.dimension && (
            <span className="rounded-md bg-slate-200/80 px-2 py-0.5 text-[11px] font-medium text-slate-700">
              {DIMENSION_LABEL[checkpoint.dimension]}
            </span>
          )}
          {checkpoint.paragraphId && (
            <span className="text-xs text-slate-500">Paragraph {checkpoint.paragraphId}</span>
          )}
        </div>
        <ListenButton
          title={`${packTitle} — Checkpoint ${index + 1}`}
          text={speechText}
          label="Listen"
          compact
        />
      </div>
      <p className="mt-3 text-[0.97rem] font-medium leading-6 text-slate-900">
        {checkpoint.question}
      </p>
      <div className="mt-3.5 flex flex-wrap items-center gap-2">
        {checkpoint.hint && (
          <Button
            type="button"
            variant="secondary"
            className="!min-h-9 !px-3 text-xs"
            aria-expanded={showHint}
            onClick={() => setShowHint((prev) => !prev)}
          >
            {showHint ? 'Hide hint' : 'Show hint'}
          </Button>
        )}
        <Button
          type="button"
          variant={showAnswer ? 'secondary' : 'primary'}
          className="!min-h-9 !px-3.5 text-xs"
          aria-expanded={showAnswer}
          onClick={() => setShowAnswer((prev) => !prev)}
        >
          {showAnswer ? 'Hide answer' : 'Reveal answer'}
        </Button>
      </div>
      {showHint && checkpoint.hint && (
        <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-sm leading-6 text-amber-950">
          <span className="font-semibold">Hint: </span>
          {checkpoint.hint}
        </div>
      )}
      {showAnswer && (
        <div className="mt-3 rounded-lg border border-teal-200 bg-teal-50/70 px-3.5 py-2.5 text-sm leading-6 text-teal-950">
          <span className="font-semibold">Answer: </span>
          {checkpoint.answer}
        </div>
      )}
    </div>
  )
}

function RecallCheckpointsSection({
  packTitle,
  checkpoints,
}: {
  packTitle: string
  checkpoints: RecallCheckpoint[]
}) {
  if (checkpoints.length === 0) return null
  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
      <div className="border-b border-slate-200 px-5 py-5 sm:px-7">
        <h2 className="text-xl font-semibold text-slate-900">Recall checkpoints</h2>
        <p className="mt-1 text-sm text-slate-600">
          Retrieve the answer from memory first, then reveal a hint or check your response.
        </p>
      </div>
      <div className="space-y-3.5 p-5 sm:p-7">
        {checkpoints.map((cp, idx) => (
          <RecallCheckpointCard key={idx} packTitle={packTitle} checkpoint={cp} index={idx} />
        ))}
      </div>
    </section>
  )
}

function RapidRevisionSheet({
  pack,
  blueprint,
}: {
  pack: Pack
  blueprint: KnowledgeBlueprint
}) {
  const domainKey = blueprint.domainType ?? 'general'
  const baseDomain = DOMAIN_LABEL[domainKey] ?? 'General Study'
  const domainBadge =
    domainKey === 'foreign_language' && blueprint.languageTarget
      ? `${baseDomain} · ${blueprint.languageTarget}`
      : baseDomain
  const enumerations = (blueprint.concepts ?? []).flatMap((concept) =>
    (concept.enumerations ?? []).map((en) => ({ ...en, conceptName: concept.name })),
  )
  const rapidRevision = blueprint.rapidRevision ?? []

  return (
    <section className="overflow-hidden rounded-2xl border border-teal-200 bg-white shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-teal-100 bg-teal-50/60 px-5 py-5 sm:px-7">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-xl font-semibold text-slate-900">Rapid revision sheet</h2>
            <span className="rounded-full bg-teal-100 px-3 py-0.5 text-xs font-semibold text-teal-900">
              {domainBadge}
            </span>
          </div>
          <p className="text-sm text-slate-600">
            Condensed high-yield overview, must-memorize lists, takeaways, and key terms.
          </p>
        </div>
        <ListenButton
          title={`${pack.title} — Rapid revision sheet`}
          text={buildRapidRevisionSpeechText(pack, blueprint)}
          label="Listen"
          compact
        />
      </div>

      <div className="divide-y divide-slate-200 px-5 sm:px-7">
        {blueprint.overview && (
          <div className="py-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-teal-800">Overview</h3>
            <p className="mt-2 text-sm leading-6 text-slate-700">{blueprint.overview}</p>
          </div>
        )}

        {enumerations.length > 0 && (
          <div className="py-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-amber-900">
              Must-Memorize Lists
            </h3>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              {enumerations.map((en, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-amber-200/80 bg-amber-50/40 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-slate-900">{en.title}</p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          en.isCompleteInSource !== false
                            ? 'bg-amber-100 text-amber-900'
                            : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {en.isCompleteInSource !== false ? 'Complete list' : 'Illustrative'}
                      </span>
                      {en.ordered && (
                        <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-900">
                          Ordered
                        </span>
                      )}
                    </div>
                  </div>
                  {en.ordered ? (
                    <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-slate-700">
                      {en.items.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ol>
                  ) : (
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
                      {en.items.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {rapidRevision.length > 0 && (
          <div className="py-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-indigo-900">
              High-Yield Takeaways
            </h3>
            <ul className="mt-3 space-y-2 text-sm leading-6 text-slate-800">
              {rapidRevision.map((takeaway, idx) => (
                <li key={idx} className="flex items-start gap-2.5">
                  <span
                    aria-hidden="true"
                    className="mt-2 size-1.5 shrink-0 rounded-full bg-teal-600"
                  />
                  <span>{takeaway}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {pack.guide.length > 0 && (
          <div className="py-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Key Terms
            </h3>
            <dl className="mt-3 grid gap-3 sm:grid-cols-2">
              {pack.guide.map((concept, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5"
                >
                  <dt className="text-sm font-semibold text-slate-900">{concept.label}</dt>
                  <dd className="mt-1 text-sm leading-6 text-slate-700">{concept.description}</dd>
                </div>
              ))}
            </dl>
          </div>
        )}
      </div>
    </section>
  )
}

function BlueprintSummaryCard({ blueprint }: { blueprint: KnowledgeBlueprint }) {
  const domainKey = blueprint.domainType ?? 'general'
  const baseDomain = DOMAIN_LABEL[domainKey] ?? 'General Study'
  const domainBadge =
    domainKey === 'foreign_language' && blueprint.languageTarget
      ? `${baseDomain} · ${blueprint.languageTarget}`
      : baseDomain
  const concepts = blueprint.concepts ?? []
  const enumerations = concepts.flatMap((concept) =>
    (concept.enumerations ?? []).map((en) => ({ ...en, conceptName: concept.name })),
  )

  return (
    <details
      open
      className="group overflow-hidden rounded-2xl border border-teal-200/80 bg-gradient-to-br from-teal-50/70 via-white to-white"
    >
      <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-3 px-5 py-4 sm:px-7 sm:py-5">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="text-lg font-semibold text-slate-900">
            Knowledge Blueprint &amp; Must-Memorize Lists
          </h2>
          <span className="rounded-full bg-teal-100 px-3 py-0.5 text-xs font-semibold text-teal-900">
            {domainBadge}
          </span>
        </div>
        <div className="flex items-center gap-3 text-xs font-medium text-slate-600">
          <span>
            {concepts.length} concept{concepts.length === 1 ? '' : 's'}
          </span>
          {enumerations.length > 0 && (
            <span>
              {enumerations.length} list{enumerations.length === 1 ? '' : 's'}
            </span>
          )}
          <span className="text-teal-800 transition-transform group-open:rotate-180" aria-hidden="true">
            ▾
          </span>
        </div>
      </summary>
      <div className="space-y-5 border-t border-teal-100 px-5 py-5 sm:px-7">
        {blueprint.overview && (
          <p className="text-sm leading-6 text-slate-700">{blueprint.overview}</p>
        )}
        {enumerations.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-amber-900">
              Must-Memorize Lists
            </h3>
            <div className="grid gap-3 sm:grid-cols-2">
              {enumerations.map((en, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-amber-200/80 bg-amber-50/40 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-slate-900">{en.title}</p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          en.isCompleteInSource !== false
                            ? 'bg-amber-100 text-amber-900'
                            : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {en.isCompleteInSource !== false
                          ? 'Complete list from source'
                          : 'Illustrative list'}
                      </span>
                      {en.ordered && (
                        <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-900">
                          Ordered
                        </span>
                      )}
                    </div>
                  </div>
                  {en.ordered ? (
                    <ol className="mt-2.5 list-decimal space-y-1 pl-5 text-sm text-slate-700">
                      {en.items.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ol>
                  ) : (
                    <ul className="mt-2.5 list-disc space-y-1 pl-5 text-sm text-slate-700">
                      {en.items.map((item, i) => (
                        <li key={i}>{item}</li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
        {concepts.length > 0 && (
          <div className="space-y-2.5">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Core topics in this pack
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Key ideas from your reading. Expand any topic for essential facts and common traps.
              </p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {concepts.map((concept) => {
                const facts = concept.essentialFacts ?? []
                const confusions = concept.commonConfusions ?? []
                const hasDetails = facts.length > 0 || confusions.length > 0
                return (
                  <div
                    key={concept.conceptId}
                    className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs"
                  >
                    <p className="text-sm font-semibold text-slate-900">{concept.name}</p>
                    {concept.corePrinciple && (
                      <p className="mt-1 text-xs leading-relaxed text-slate-600">
                        {concept.corePrinciple}
                      </p>
                    )}
                    {hasDetails && (
                      <details className="mt-2 group">
                        <summary className="cursor-pointer list-none text-xs font-semibold text-indigo-700 hover:text-indigo-800">
                          <span className="group-open:hidden">Show key facts &amp; traps ▾</span>
                          <span className="hidden group-open:inline">Hide details ▴</span>
                        </summary>
                        <div className="mt-2 space-y-2 border-t border-slate-100 pt-2 text-xs text-slate-700">
                          {facts.length > 0 && (
                            <ul className="list-disc space-y-1 pl-4">
                              {facts.map((fact, idx) => (
                                <li key={idx}>{fact}</li>
                              ))}
                            </ul>
                          )}
                          {confusions.length > 0 && (
                            <div className="rounded-lg bg-amber-50/70 px-2.5 py-2 text-amber-950">
                              <span className="font-semibold">Watch out: </span>
                              {confusions.join(' ')}
                            </div>
                          )}
                        </div>
                      </details>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </div>
    </details>
  )
}

function StudyPack({ pack }: { pack: Pack }) {
  const navigate = useNavigate()
  const cache = useQueryClient()
  const [params, setParams] = useSearchParams()
  const [includeAnswers, setIncludeAnswers] = useState(false)
  const [reviewMode, setReviewMode] = useState<'full' | 'rapid'>('full')
  const tab = params.get('tab') || 'review'
  const hasRapidSheet = Boolean(
    pack.blueprint &&
      ((pack.blueprint.rapidRevision?.length ?? 0) > 0 ||
        (pack.blueprint.concepts ?? []).some((c) => (c.enumerations?.length ?? 0) > 0)),
  )
  const checkpoints = pack.blueprint?.checkpoints ?? []
  const page = Math.max(1, Number(params.get('page')) || 1)
  const guideProgressKey = ['packs', 'guide-progress', pack.id] as const
  const guideProgress = useQuery({
    queryKey: guideProgressKey,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/packs/{pack_id}/guide-progress', {
        params: { path: { pack_id: pack.id } },
      })
      if (error || !data) throw error ?? new Error('Could not load study guide progress.')
      return data
    },
  })
  const [pendingTerms, setPendingTerms] = useState<number[] | null>(null)
  const saveGuideProgress = useMutation({
    mutationFn: async (completedTerms: number[]) => {
      const { data, error } = await api.PUT('/api/v1/packs/{pack_id}/guide-progress', {
        params: { path: { pack_id: pack.id } },
        body: { completedTerms },
      })
      if (error || !data) throw error ?? new Error('Could not save study guide progress.')
      return data
    },
    onMutate: (completedTerms) => {
      void cache.cancelQueries({ queryKey: guideProgressKey })
      const previous = cache.getQueryData<components['schemas']['GuideProgressOut']>(guideProgressKey)
      cache.setQueryData<components['schemas']['GuideProgressOut']>(guideProgressKey, {
        packId: pack.id,
        completedTerms,
        totalTerms: previous?.totalTerms ?? pack.guide.length,
        updatedAt: previous?.updatedAt ?? null,
      })
      return { previous }
    },
    onError: (error, _terms, context) => {
      setPendingTerms(null)
      if (context?.previous) cache.setQueryData(guideProgressKey, context.previous)
      toast({ tone: 'error', title: 'Could not save progress', body: errorMessage(error) })
    },
    onSuccess: (data) => {
      cache.setQueryData(guideProgressKey, data)
      setPendingTerms(null)
    },
  })
  const completedSet = new Set(pendingTerms ?? guideProgress.data?.completedTerms ?? [])
  function toggleConcept(index: number) {
    const next = new Set(completedSet)
    if (next.has(index)) next.delete(index)
    else next.add(index)
    const sorted = [...next].sort((a, b) => a - b)
    setPendingTerms(sorted)
    saveGuideProgress.mutate(sorted)
  }
  const start = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/attempts', { body: { packId: pack.id } })
      if (error || !data) throw error ?? new Error('Could not start practice.')
      return data
    },
    onSuccess: (attempt) => navigate(`/practice/${attempt.id}`),
  })
  const attempts = useQuery({
    queryKey: ['attempts', 'pack-history', pack.id],
    enabled: tab === 'revisit',
    queryFn: async ({ signal }) => {
      const { data, error } = await api.GET('/api/v1/attempts', {
        params: { query: { page: 1, limit: 100, sort: 'newest' } },
        signal,
      })
      if (error || !data) throw error ?? new Error('Could not load practice history.')
      const items = [...data.data]
      // ponytail: read all summary pages for this pilot; add an API pack filter for large histories.
      for (let next = 2; next <= data.meta.total_pages; next++) {
        const result = await api.GET('/api/v1/attempts', {
          params: { query: { page: next, limit: 100, sort: 'newest' } },
          signal,
        })
        if (result.error || !result.data)
          throw result.error ?? new Error('Could not load practice history.')
        items.push(...result.data.data)
      }
      const packItems = items.filter((item) => item.packId === pack.id)
      return { items: packItems, total: packItems.length, pageSize: data.meta.limit }
    },
  })
  return (
    <>
      <BackLink fallback={{ to: '/packs', label: 'Study packs' }} className="mb-2" />
      <PageHeader
        title={pack.title}
        actions={
          <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
            <label className="inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700 sm:min-h-11">
              <input
                type="checkbox"
                checked={includeAnswers}
                onChange={(event) => setIncludeAnswers(event.target.checked)}
                className="size-4 rounded border-slate-300 text-brand"
              />
              Include answer key
            </label>
            <a
              href={`/api/v1/packs/${pack.id}/export?format=pdf&includeAnswers=${includeAnswers}`}
              download
              className={buttonClass('secondary', '!min-h-10 sm:!min-h-11')}
            >
              Export PDF
            </a>
            <Link className={buttonClass('secondary', '!min-h-10 sm:!min-h-11')} to={`/packs/${pack.id}/edit`}>
              Edit pack
            </Link>
          </div>
        }
      />
      <div className="mb-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-slate-600">
        <span className="rounded-full bg-teal-100 px-3 py-1 font-medium text-teal-900">{pack.aiGenerated ? 'AI generated' : 'Study material'}</span>
        {pack.sourceLabel && <span className="font-medium text-ink">{pack.sourceLabel}</span>}
        <Link to={`/lessons/${pack.lessonId}`} className={linkClass}>Open lesson</Link>
        <span>{pack.guide.length} concepts</span>
        <span>{pack.questions.length} questions</span>
        <span>{pack.sourceParagraphs.length} source passages</span>
      </div>
      {pack.source && <SourceCredit source={pack.source} className="-mt-3 mb-6 max-w-3xl" />}
      <nav aria-label="Study sections" className="mb-8 grid grid-cols-4 gap-1 rounded-xl border border-slate-200 bg-white p-1.5 sm:max-w-xl">
        {['review', 'map', 'practice', 'revisit'].map((name) => (
          <Button
            key={name}
            variant={tab === name ? 'primary' : 'secondary'}
            className={tab === name ? 'shadow-sm' : '!border-transparent !bg-transparent'}
            aria-current={tab === name ? 'page' : undefined}
            onClick={() => setParams({ tab: name })}
          >
            {name[0].toUpperCase() + name.slice(1)}
          </Button>
        ))}
      </nav>
      {tab === 'review' && (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_19rem]">
          <div className="min-w-0 space-y-6">
          {hasRapidSheet && (
            <div
              role="group"
              aria-label="Review view mode"
              className="inline-flex rounded-xl border border-slate-200 bg-white p-1"
            >
              <button
                type="button"
                aria-pressed={reviewMode === 'full'}
                onClick={() => setReviewMode('full')}
                className={`rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
                  reviewMode === 'full'
                    ? 'bg-brand text-on-brand shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Full reviewer
              </button>
              <button
                type="button"
                aria-pressed={reviewMode === 'rapid'}
                onClick={() => setReviewMode('rapid')}
                className={`rounded-lg px-3.5 py-1.5 text-sm font-medium transition-colors ${
                  reviewMode === 'rapid'
                    ? 'bg-brand text-on-brand shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Rapid revision sheet
              </button>
            </div>
          )}
          {reviewMode === 'rapid' && pack.blueprint ? (
            <RapidRevisionSheet pack={pack} blueprint={pack.blueprint} />
          ) : (
            <>
          {pack.blueprint && <BlueprintSummaryCard blueprint={pack.blueprint} />}
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-5 sm:px-7 sm:py-6">
              <div>
                <h2 className="text-xl font-semibold">Concept guide</h2>
                <p className="mt-1 text-sm text-slate-600">The essential ideas from your material</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <ListenButton
                  title={`${pack.title} — Concept guide`}
                  text={buildGuideSpeechText(pack)}
                  label="Listen to guide"
                  compact
                />
                <TeacherLectureButton
                  title={pack.title}
                  packId={pack.id}
                  compact
                />
                <p className="text-sm font-medium text-teal-800">
                  {completedSet.size} of {pack.guide.length} concepts reviewed
                </p>
              </div>
            </div>
            <div className="divide-y divide-slate-200 px-5 sm:px-7">
            {pack.guide.map((concept, index) => {
              const reviewed = completedSet.has(index)
              return (
              <div key={index} className="flex items-start gap-3 py-5">
                <input
                  type="checkbox"
                  checked={reviewed}
                  onChange={() => toggleConcept(index)}
                  aria-label={`Mark ${concept.label} as reviewed`}
                  className="mt-1 size-4 shrink-0 cursor-pointer rounded border-slate-300 text-brand focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                />
                <div className="min-w-0 flex-1">
                <h3 className={`font-semibold ${reviewed ? 'text-slate-500 line-through' : 'text-slate-900'}`}>{concept.label}</h3>
                <p className="mt-2 whitespace-pre-wrap break-words leading-7 text-slate-700">
                  {concept.description}
                </p>
                </div>
              </div>
              )
            })}
            </div>
          </section>
          <RecallCheckpointsSection packTitle={pack.title} checkpoints={checkpoints} />
          {pack.sections?.map((section, index) => <SectionTable key={index} section={section} />)}
          {!pack.sections && !!pack.comparison?.length && (
            <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
              <h2 className="border-b border-slate-200 px-5 py-5 text-xl font-semibold sm:px-7">Compare concepts</h2>
              <dl className="divide-y divide-slate-200 px-5 sm:px-7">
                {pack.comparison.map((concept, index) => (
                  <div key={index} className="grid gap-2 py-4 md:grid-cols-3 md:gap-4">
                    <dt className="font-semibold text-teal-900">{concept.label}</dt>
                    <dd className="whitespace-pre-wrap break-words leading-7 text-slate-700 md:col-span-2">
                      {concept.description}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
          <PackAskPanel packId={pack.id} packTitle={pack.title} />
            </>
          )}
          </div>
          <aside className="order-first min-w-0 space-y-5 xl:order-last xl:sticky xl:top-6">
          <div className="rounded-2xl bg-panel p-5 text-white sm:p-6">
            <h2 className="text-xl font-semibold">Ready to practice?</h2>
            <p className="mt-2 text-sm leading-6 text-paper/85">Work through {pack.questions.length} questions and explore the supporting source passages as you go.</p>
            <button type="button" className="cta-accent mt-5 w-full justify-center" onClick={() => setParams({ tab: 'practice' })}>Go to practice <span aria-hidden="true">→</span></button>
          </div>
          {pack.aiGenerated && (
            <p className="text-sm leading-6 text-slate-600">AI generated study material. Check supporting passages when reviewing an answer.</p>
          )}
          <details className="rounded-2xl border border-slate-200 bg-white p-5">
            <summary className="cursor-pointer font-semibold text-slate-900">Original source passages <span className="font-normal text-slate-500">({pack.sourceParagraphs.length})</span></summary>
            <ol className="mt-4 divide-y divide-slate-200">
              {pack.sourceParagraphs.map((paragraph) => (
                <li key={paragraph.id} className="py-3">
                  <p className="text-xs font-semibold text-teal-800">Paragraph {paragraph.id}</p>
                  <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{paragraph.text}</p>
                  <div className="mt-2">
                    <ReadingLink source={{ lessonId: pack.lessonId, label: pack.sourceLabel }} quote={paragraph.text} />
                  </div>
                </li>
              ))}
            </ol>
          </details>
          </aside>
        </div>
      )}
      {tab === 'map' && <MindMap pack={pack} />}
      {tab === 'practice' && (
        <section className="grid overflow-hidden rounded-2xl border border-slate-200 bg-white sm:grid-cols-[minmax(0,1fr)_12rem]">
          <div className="space-y-4 p-6 sm:p-8">
          <h2 className="text-2xl font-semibold">Practice this chapter</h2>
          <p className="max-w-prose leading-7 text-slate-700">
            Answer {pack.questions.length} questions. After each answer, read the explanation and
            its source passage. Your progress is saved as you answer.
          </p>
          {start.isError && (
            <p role="alert" className="text-red-700">
              {errorMessage(start.error)}
            </p>
          )}
          <Button disabled={start.isPending} onClick={() => start.mutate()}>
            {start.isPending ? 'Starting…' : 'Start practice'}
          </Button>
          </div>
          <div className="flex flex-col justify-center border-t border-teal-100 bg-teal-50 p-6 text-teal-950 sm:border-l sm:border-t-0">
            <p className="text-5xl font-semibold tabular-nums">{pack.questions.length}</p>
            <p className="mt-2 text-sm font-medium">Practice questions</p>
            <p className="mt-1 text-xs leading-5 text-teal-800">With feedback and source references</p>
          </div>
        </section>
      )}
      {tab === 'revisit' && (
        <section>
          <h2 className="mb-4 text-lg font-semibold">Practice history</h2>
          {attempts.isPending ? (
            <Spinner label="Loading practice history…" />
          ) : attempts.isError ? (
            <p role="alert">
              {errorMessage(attempts.error)}{' '}
              <Button onClick={() => attempts.refetch()}>Try again</Button>
            </p>
          ) : (
            <>
              {attempts.data.items.slice(
                (page - 1) * attempts.data.pageSize,
                page * attempts.data.pageSize,
              ).length === 0 ? (
                <EmptyState title="No attempts for this pack on this page">
                  <Button onClick={() => setParams({ tab: 'practice' })}>Go to practice</Button>
                </EmptyState>
              ) : (
                <ul className="divide-y divide-slate-200 overflow-hidden rounded-2xl border border-slate-200 bg-white">
                  {attempts.data.items
                    .slice((page - 1) * attempts.data.pageSize, page * attempts.data.pageSize)
                    .map((attempt) => (
                      <li
                        key={attempt.id}
                        className="flex flex-wrap items-center justify-between gap-3 px-5 py-4"
                      >
                        <div className="flex flex-wrap items-center gap-3">
                          <span className={`rounded-lg px-3 py-2 text-sm font-semibold tabular-nums ${attempt.status === 'completed' ? 'bg-teal-50 text-teal-900' : 'bg-amber-50 text-amber-900'}`}>
                            {attempt.status === 'completed' ? `${attempt.score} / ${attempt.total}` : 'In progress'}
                          </span>
                          <span className="text-sm text-slate-600">{dateFmt.format(new Date(attempt.startedAt))}</span>
                        </div>
                        <Link
                          className={linkClass}
                          to={
                            attempt.status === 'completed'
                              ? `/attempts/${attempt.id}`
                              : `/practice/${attempt.id}`
                          }
                        >
                          {attempt.status === 'completed' ? 'Review results' : 'Continue practice'}
                        </Link>
                      </li>
                    ))}
                </ul>
              )}
              <nav
                aria-label="Practice history pages"
                className="mt-4 flex items-center justify-between gap-3"
              >
                <Button
                  variant="secondary"
                  disabled={page <= 1}
                  onClick={() => setParams({ tab: 'revisit', page: String(page - 1) })}
                >
                  Previous
                </Button>
                <span className="text-sm">
                  Page {page} of{' '}
                  {Math.max(1, Math.ceil(attempts.data.total / attempts.data.pageSize))}
                </span>
                <Button
                  variant="secondary"
                  disabled={page * attempts.data.pageSize >= attempts.data.total}
                  onClick={() => setParams({ tab: 'revisit', page: String(page + 1) })}
                >
                  Next
                </Button>
              </nav>
            </>
          )}
        </section>
      )}
    </>
  )
}

function Practice({ attemptId }: { attemptId: string }) {
  const attempt = useAttempt(attemptId)
  if (attempt.isPending) return <Spinner label="Loading practice…" />
  if (attempt.isError)
    return (
      <LoadError
        error={attempt.error}
        thing="Practice attempt"
        onRetry={() => attempt.refetch()}
        back={{ to: '/packs', label: 'Back to packs' }}
      />
    )
  return <Quiz key={attemptId} attemptId={attemptId} />
}

type AnswerPayload =
  | { choice: number }
  | { answerText: string }
  | { chosenPairs: number[] }
  | { chosenOrder: number[] }
  | { chosenItems: string[] }

function Quiz({ attemptId }: { attemptId: string }) {
  const { data: attempt } = useAttempt(attemptId)
  const navigate = useNavigate()
  const [dialog, confirm] = useConfirm()
  const [index, setIndex] = useState(() =>
    Math.max(
      0,
      attempt!.items.findIndex((item) => !item.answered),
    ),
  )
  const cache = useQueryClient()
  const isExam = attempt!.mode === 'exam'
  const inProgress = attempt!.status === 'in_progress'

  const bookmarks = useQuery({
    queryKey: ['learning', 'bookmarks'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/learning/bookmarks')
      if (error || !data) throw error ?? new Error('Could not load bookmarks.')
      return data
    },
  })
  const bookmarkedIds = new Set((bookmarks.data ?? []).map((bookmark) => bookmark.questionId))

  const toggleBookmark = useMutation({
    mutationFn: async ({ questionId, bookmarked }: { questionId: string; bookmarked: boolean }) => {
      if (bookmarked) {
        const { error } = await api.DELETE('/api/v1/learning/bookmarks/{question_id}', {
          params: { path: { question_id: questionId } },
        })
        if (error) throw error
      } else {
        const { error } = await api.POST('/api/v1/learning/bookmarks', {
          body: { questionId },
        })
        if (error) throw error
      }
    },
    onSuccess: () => void cache.invalidateQueries({ queryKey: ['learning', 'bookmarks'] }),
    onError: (error) => toast({ tone: 'error', title: 'Could not update bookmark', body: errorMessage(error) }),
  })

  const finish = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/attempts/{attempt_id}/finish', {
        params: { path: { attempt_id: attemptId } },
      })
      if (error || !data) throw error ?? new Error('Could not submit the exam.')
      return data
    },
    onSuccess: (data) => {
      cache.setQueryData(attemptKey(attemptId), data)
      void cache.invalidateQueries({ queryKey: ['attempts'], exact: false })
      void cache.invalidateQueries({ queryKey: reviewKey })
      navigate(`/attempts/${attemptId}`)
    },
  })

  const answer = useMutation({
    mutationFn: async ({ questionId, ...payload }: { questionId: string } & AnswerPayload) => {
      const { data, error } = await api.POST('/api/v1/attempts/{attempt_id}/answers', {
        params: { path: { attempt_id: attemptId } },
        body: { questionId, ...payload },
      })
      if (error || !data) throw error ?? new Error('Could not save your answer.')
      return data
    },
    onSuccess: (data) => {
      cache.setQueryData(attemptKey(attemptId), {
        ...attempt!,
        status: data.status,
        score: data.score,
        total: data.total,
        items: attempt!.items.map((item) => (item.id === data.item.id ? data.item : item)),
      })
      void cache.invalidateQueries({ queryKey: ['attempts'], exact: false })
      void cache.invalidateQueries({ queryKey: reviewKey })
      // The last exam answer submits the exam: reload so every item shows its feedback.
      if (isExam && data.status === 'completed') void cache.invalidateQueries({ queryKey: attemptKey(attemptId) })
    },
    onError: (error) => {
      void cache.invalidateQueries({ queryKey: attemptKey(attemptId) })
      if (apiError(error)?.code === 'attempt_closed') {
        toast({ tone: 'info', title: 'Time is up', body: 'Your exam was submitted with the answers you saved.' })
        navigate(`/attempts/${attemptId}`)
      }
    },
  })

  async function submitExam() {
    const open = attempt!.items.filter((item) => !item.answered).length
    const ok = await confirm({
      title: 'Submit your exam?',
      body: open
        ? `${open} unanswered ${open === 1 ? 'question counts' : 'questions count'} as missed and will come back in spaced review.`
        : 'You will see your score and every explanation next.',
      confirmLabel: 'Submit exam',
    })
    if (ok) finish.mutate()
  }

  const item = attempt!.items[index]
  const answeredCount = attempt!.items.filter((question) => question.answered).length
  /** Answered and graded: moving on is now the main action. */
  const checked = item.answered && !(isExam && inProgress)
  const back = attempt!.packId
    ? { to: `/packs/${attempt!.packId}`, label: 'Study pack' }
    : { to: '/practice', label: 'Practice' }
  return (
    <div className="mx-auto max-w-3xl xl:max-w-6xl">
      {dialog}
      <BackLink fallback={back} className="mb-2" />
      <PageHeader
        title={attempt!.packTitle}
        actions={
          isExam && inProgress ? (
            <Button variant="secondary" onClick={submitExam} disabled={finish.isPending}>
              {finish.isPending ? 'Submitting…' : 'Submit exam'}
            </Button>
          ) : undefined
        }
      />
      {isExam && inProgress && attempt!.deadlineAt && (
        <ExamTimer deadline={attempt!.deadlineAt} limit={attempt!.timeLimitSeconds ?? 0} onExpire={() => finish.mutate()} />
      )}
      {finish.isError && <p role="alert" className="mb-4 text-red-700">{errorMessage(finish.error)}</p>}
      <div className="mb-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-semibold text-slate-900">
            Question {index + 1} of {attempt!.total}
            {item.kind && <span className="font-normal text-slate-600"> · {KIND_LABEL[item.kind]}</span>}
          </p>
          <div className="flex items-center gap-3">
            {item.questionId && (
              <Button
                type="button"
                variant="secondary"
                className="!min-h-9 !px-3 text-xs"
                aria-pressed={bookmarkedIds.has(item.questionId)}
                disabled={toggleBookmark.isPending}
                onClick={() =>
                  toggleBookmark.mutate({
                    questionId: item.questionId!,
                    bookmarked: bookmarkedIds.has(item.questionId!),
                  })
                }
              >
                {bookmarkedIds.has(item.questionId) ? 'Bookmarked' : 'Bookmark'}
              </Button>
            )}
            <p className="text-slate-600">{answeredCount} answered</p>
          </div>
        </div>
        <div role="progressbar" aria-label="Questions answered" aria-valuenow={answeredCount} aria-valuemin={0} aria-valuemax={attempt!.total} className="h-1.5 overflow-hidden rounded-full bg-slate-200">
          <div className="h-full rounded-full bg-brand transition-[width] duration-300" style={{ width: `${answeredCount / Math.max(1, attempt!.total) * 100}%` }} />
        </div>
        <div role="group" aria-label="Go to question" className="flex flex-wrap gap-2">
          {attempt!.items.map((question, questionIndex) => (
            <button
              key={question.id}
              type="button"
              aria-label={`Question ${questionIndex + 1}${!question.answered ? '' : !question.feedback ? ', answered' : question.isCorrect ? ', correct' : ', missed'}`}
              aria-current={index === questionIndex ? 'step' : undefined}
              disabled={answer.isPending || (!isExam && questionIndex > index && !question.answered && !attempt!.items.slice(0, questionIndex).every((entry) => entry.answered))}
              onClick={() => { answer.reset(); setIndex(questionIndex) }}
              className={`size-10 rounded-full border text-[0.95rem] font-semibold tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-40 ${stepClass(question, index === questionIndex)}`}
            >{questionIndex + 1}</button>
          ))}
        </div>
      </div>
      <QuizItem
        key={item.id}
        item={item}
        exam={isExam && inProgress}
        pending={answer.isPending}
        error={answer.isError ? errorMessage(answer.error) : undefined}
        onAnswer={(payload) => answer.mutate({ questionId: item.id, ...payload })}
      />
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        <Button
          variant="ghost"
          disabled={index === 0 || answer.isPending}
          onClick={() => {
            answer.reset()
            setIndex(index - 1)
          }}
        >
          Previous question
        </Button>
        {index < attempt!.items.length - 1 ? (
          <Button
            variant={checked ? 'primary' : 'ghost'}
            className={checked ? 'min-h-12 rounded-full px-6 text-base' : 'text-indigo-700'}
            disabled={(!isExam && !item.answered) || answer.isPending}
            onClick={() => {
              answer.reset()
              setIndex(index + 1)
            }}
          >
            {isExam && inProgress && !item.answered ? 'Skip for now' : 'Next question'}
            {checked && <span aria-hidden="true">→</span>}
          </Button>
        ) : isExam && inProgress ? (
          <Button onClick={submitExam} disabled={finish.isPending}>Submit exam</Button>
        ) : (
          attempt!.status === 'completed' && (
            <Link className={buttonClass()} to={`/attempts/${attemptId}`}>
              View results
            </Link>
          )
        )}
      </div>
    </div>
  )
}

/** Current step filled; checked steps teal when right, red when missed; saved exam answers plain teal. */
function stepClass(question: AttemptItem, current: boolean) {
  if (current) return 'border-brand bg-brand text-on-brand'
  if (question.answered && question.feedback && !question.isCorrect) return 'border-rose-300 bg-rose-50 text-rose-800'
  if (question.answered) return 'border-teal-200 bg-teal-50 text-teal-900'
  return 'border-slate-300 bg-surface text-slate-700'
}

const OPTION = {
  plain: 'border-[1.5px] border-slate-300 bg-surface',
  brand: 'border-2 border-brand bg-indigo-50 font-semibold shadow-sm',
  teal: 'border-2 border-teal-500 bg-teal-50',
  rose: 'border-2 border-rose-400 bg-rose-50',
}
const BADGE = {
  plain: 'border-[1.5px] border-slate-400 text-slate-700',
  brand: 'bg-brand text-on-brand',
  teal: 'bg-teal-600 text-white',
  rose: 'bg-rose-600 text-white',
}

/** Countdown for exams. Announces only at milestones so screen readers are not flooded. */
function ExamTimer({ deadline, limit, onExpire }: { deadline: string; limit: number; onExpire: () => void }) {
  const end = new Date(deadline).getTime()
  const [now, setNow] = useState(() => Date.now())
  const expired = useRef(false)
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [])
  const left = Math.max(0, Math.round((end - now) / 1000))
  useEffect(() => {
    if (left === 0 && !expired.current) {
      expired.current = true
      onExpire()
    }
  }, [left, onExpire])
  const minutes = Math.floor(left / 60)
  const seconds = left % 60
  const low = left <= 60
  const warn = left <= 5 * 60
  const milestone = left <= 0 ? 'Time is up' : left <= 60 ? '1 minute left' : left <= 300 ? '5 minutes left' : ''
  return (
    <div className={`sticky top-2 z-10 mb-4 flex items-center gap-3 rounded-xl border px-4 py-2.5 shadow-sm ${low ? 'border-red-300 bg-red-50 text-red-900' : warn ? 'border-amber-300 bg-amber-50 text-amber-950' : 'border-line bg-surface text-ink'}`}>
      <span className="text-sm font-medium">Time left</span>
      <span className="font-mono text-xl font-semibold tabular-nums" role="timer" aria-label={`${minutes} minutes ${seconds} seconds left`}>
        {String(minutes).padStart(2, '0')}:{String(seconds).padStart(2, '0')}
      </span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200" aria-hidden="true">
        <div className={`h-full rounded-full transition-[width] duration-1000 ${low ? 'bg-red-500' : warn ? 'bg-amber-500' : 'bg-brand'}`} style={{ width: `${limit ? Math.min(100, (left / limit) * 100) : 0}%` }} />
      </div>
      <span className="sr-only" aria-live="assertive">{milestone}</span>
    </div>
  )
}

const RUBRIC_FORMAT_LABEL: Record<string, string> = {
  short_explanation: 'Short explanation',
  worked_problem: 'Worked problem',
  case_analysis: 'Case analysis',
}

function QuizItem({
  item,
  exam = false,
  pending,
  error,
  onAnswer,
}: {
  item: AttemptItem
  exam?: boolean
  pending: boolean
  error?: string
  onAnswer: (payload: AnswerPayload) => void
}) {
  const [choice, setChoice] = useState<number | null>(item.chosenChoice ?? null)
  const [typed, setTyped] = useState(item.chosenText ?? '')
  const isMatching = item.questionType === 'matching' && !!item.leftItems?.length && !!item.rightItems?.length
  const isSequencing = item.questionType === 'sequencing' && !!item.sequenceItems?.length
  const isEnumeration = item.questionType === 'enumeration'
  const isFillInTheBlank = item.questionType === 'fill_in_the_blank'
  const isRubricOpen =
    item.questionType === 'short_explanation' ||
    item.questionType === 'worked_problem' ||
    item.questionType === 'case_analysis'
  const identification =
    !isMatching &&
    !isSequencing &&
    !isEnumeration &&
    !isFillInTheBlank &&
    !isRubricOpen &&
    item.choices.length === 0
  const isTextInput = isFillInTheBlank || isRubricOpen || identification
  const requiredCount = item.requiredCount ?? 3
  const [enumRows, setEnumRows] = useState<string[]>(() => {
    if (item.chosenItems?.length) {
      const padded = [...item.chosenItems]
      while (padded.length < requiredCount) padded.push('')
      return padded
    }
    return Array.from({ length: requiredCount }, () => '')
  })
  const [pairs, setPairs] = useState<number[]>(() =>
    item.chosenPairs?.length ? [...item.chosenPairs] : (item.leftItems ?? []).map(() => -1),
  )
  const [order, setOrder] = useState<number[]>(() =>
    item.chosenOrder?.length ? [...item.chosenOrder] : (item.sequenceItems ?? []).map((_, idx) => idx),
  )
  const hasAllPairs = pairs.length > 0 && pairs.every((value) => value >= 0)
  const hasDuplicatePairs = hasAllPairs && new Set(pairs).size !== pairs.length
  const matchingReady = hasAllPairs && !hasDuplicatePairs
  const hasEnumEntries = enumRows.some((row) => row.trim().length > 0)
  const ready = isMatching
    ? matchingReady
    : isSequencing
      ? order.length > 0
      : isEnumeration
        ? hasEnumEntries
        : isTextInput
          ? typed.trim().length > 0
          : choice !== null
  const graded = item.answered && !!item.feedback
  const questionSpeechText = [
    item.prompt,
    !isMatching && !isSequencing && !isEnumeration && !isFillInTheBlank && !isRubricOpen && item.choices.length > 0
      ? item.choices.map((option, idx) => `${LETTERS[idx]}. ${option}`).join('. ')
      : '',
    isMatching && item.leftItems?.length && item.rightItems?.length
      ? `Match these items: ${item.leftItems.join(', ')}. Options: ${item.rightItems.join(', ')}.`
      : '',
    isSequencing && item.sequenceItems?.length
      ? `Arrange in order: ${item.sequenceItems.join('. ')}.`
      : '',
    isEnumeration
      ? `List ${requiredCount} item${requiredCount === 1 ? '' : 's'}${item.enumerationOrdered ? ' in order' : ''}.`
      : '',
  ]
    .filter(Boolean)
    .join('\n\n')

  function moveStep(pos: number, delta: -1 | 1) {
    const target = pos + delta
    if (target < 0 || target >= order.length) return
    setOrder((prev) => {
      const next = [...prev]
      ;[next[pos], next[target]] = [next[target], next[pos]]
      return next
    })
  }

  // Wide screens: question on the left, feedback and the cited passage on the right.
  return (
    <section className="rounded-2xl border border-line bg-surface p-5 sm:p-8 xl:grid xl:grid-cols-[minmax(0,1fr)_minmax(0,0.92fr)] xl:gap-10">
      <div className="space-y-6">
      <form
        onSubmit={(event) => {
          event.preventDefault()
          if (isMatching && matchingReady) onAnswer({ chosenPairs: pairs })
          else if (isSequencing && order.length > 0) onAnswer({ chosenOrder: order })
          else if (isEnumeration && hasEnumEntries)
            onAnswer({ chosenItems: enumRows.map((row) => row.trim()).filter(Boolean) })
          else if (isTextInput && typed.trim()) onAnswer({ answerText: typed.trim() })
          else if (choice !== null) onAnswer({ choice })
        }}
      >
        <div className="mb-6 flex items-start justify-between gap-3">
          <h2 id={`question-prompt-${item.id}`} className="min-w-0 flex-1 text-xl font-semibold leading-snug text-slate-950 sm:text-2xl">{item.prompt}</h2>
          <ListenButton
            title="Practice question"
            text={questionSpeechText}
            compact
            ariaLabel="Listen to question"
            className="shrink-0"
          />
        </div>
        <fieldset aria-labelledby={`question-prompt-${item.id}`} disabled={item.answered || pending} className="space-y-3">
          {isMatching && item.leftItems && item.rightItems && (
            <div className="space-y-3">
              {item.leftItems.map((leftLabel, leftIdx) => (
                <div
                  key={leftIdx}
                  className="flex flex-col gap-2 rounded-xl border border-slate-200 bg-surface p-3.5 sm:flex-row sm:items-center sm:justify-between sm:gap-4"
                >
                  <span className="text-sm font-semibold text-slate-900">{leftLabel}</span>
                  <select
                    aria-label={`Match for ${leftLabel}`}
                    className={`${inputClass} sm:w-64`}
                    value={pairs[leftIdx] ?? -1}
                    onChange={(event) => {
                      const nextValue = Number(event.target.value)
                      setPairs((prev) => prev.map((value, idx) => (idx === leftIdx ? nextValue : value)))
                    }}
                  >
                    <option value={-1}>Select a match…</option>
                    {item.rightItems!.map((rightLabel, rightIdx) => (
                      <option key={rightIdx} value={rightIdx}>
                        {rightLabel}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
              {hasDuplicatePairs && (
                <p role="alert" className="text-sm text-rose-700">
                  Each right-hand option can only be matched once.
                </p>
              )}
            </div>
          )}
          {isSequencing && item.sequenceItems && (
            <ol className="space-y-2.5">
              {order.map((itemIdx, pos) => (
                <li
                  key={itemIdx}
                  className="flex items-center gap-3 rounded-xl border border-slate-200 bg-surface px-4 py-3"
                >
                  <span className="grid size-7 shrink-0 place-items-center rounded-full bg-slate-100 text-xs font-semibold tabular-nums text-slate-700">
                    {pos + 1}
                  </span>
                  <span className="min-w-0 flex-1 break-words text-sm font-medium text-slate-900">
                    {item.sequenceItems![itemIdx]}
                  </span>
                  <div className="flex shrink-0 gap-1">
                    <Button
                      type="button"
                      variant="secondary"
                      className="!min-h-8 !px-2.5 text-xs"
                      disabled={pos === 0 || item.answered || pending}
                      aria-label={`Move step ${pos + 1} up`}
                      onClick={() => moveStep(pos, -1)}
                    >
                      Up
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      className="!min-h-8 !px-2.5 text-xs"
                      disabled={pos === order.length - 1 || item.answered || pending}
                      aria-label={`Move step ${pos + 1} down`}
                      onClick={() => moveStep(pos, 1)}
                    >
                      Down
                    </Button>
                  </div>
                </li>
              ))}
            </ol>
          )}
          {isEnumeration && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium text-slate-700">
                  Enter {requiredCount} required item{requiredCount === 1 ? '' : 's'}
                </p>
                {item.enumerationOrdered && (
                  <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-900">
                    Order matters
                  </span>
                )}
              </div>
              <div className="space-y-2.5">
                {enumRows.map((rowValue, rowIdx) => (
                  <div key={rowIdx} className="flex items-center gap-2.5">
                    <span
                      aria-hidden="true"
                      className="grid size-7 shrink-0 place-items-center rounded-full bg-slate-100 text-xs font-semibold tabular-nums text-slate-700"
                    >
                      {item.enumerationOrdered ? `${rowIdx + 1}.` : '•'}
                    </span>
                    <input
                      className={inputClass}
                      value={rowValue}
                      maxLength={200}
                      autoComplete="off"
                      aria-label={
                        item.enumerationOrdered
                          ? `Item ${rowIdx + 1}`
                          : `Enumeration item ${rowIdx + 1}`
                      }
                      placeholder={
                        item.enumerationOrdered
                          ? `Step or item ${rowIdx + 1}`
                          : `Item ${rowIdx + 1}`
                      }
                      onChange={(event) => {
                        const nextVal = event.target.value
                        setEnumRows((prev) =>
                          prev.map((val, idx) => (idx === rowIdx ? nextVal : val)),
                        )
                      }}
                    />
                  </div>
                ))}
              </div>
              {!item.answered && enumRows.length < 12 && (
                <Button
                  type="button"
                  variant="secondary"
                  className="!min-h-9 !px-3 text-xs"
                  disabled={pending}
                  onClick={() => setEnumRows((prev) => [...prev, ''])}
                >
                  + Add row
                </Button>
              )}
            </div>
          )}
          {isFillInTheBlank && (
            <label className="block text-sm font-medium">
              Fill in the blank
              <input
                className={inputClass}
                value={typed}
                maxLength={300}
                onChange={(event) => setTyped(event.target.value)}
                placeholder="Type the missing word, formula, or phrase…"
                autoComplete="off"
              />
            </label>
          )}
          {isRubricOpen && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-900">
                  {RUBRIC_FORMAT_LABEL[item.questionType] ?? 'Open response'}
                </span>
                <span className="text-xs tabular-nums text-slate-500">
                  {typed.length} / 2000
                </span>
              </div>
              <label className="block text-sm font-medium">
                Your response
                <textarea
                  rows={4}
                  maxLength={2000}
                  className={`${inputClass} min-h-[7rem] resize-y leading-6`}
                  value={typed}
                  onChange={(event) => setTyped(event.target.value)}
                  placeholder="Write a clear, source-grounded response addressing every key point…"
                />
              </label>
            </div>
          )}
          {identification && <label className="block text-sm font-medium">Your answer
            <input className={inputClass} value={typed} maxLength={300} onChange={(event) => setTyped(event.target.value)} placeholder="Type a term or short answer" autoComplete="off" />
          </label>}
          {!isMatching && !isSequencing && !isEnumeration && !isFillInTheBlank && !isRubricOpen && item.choices.map((option, index) => {
            const isAnswer = graded && item.feedback?.correctChoice === index
            const isMiss = graded && !isAnswer && choice === index
            const picked = !graded && choice === index
            const tone = isAnswer ? 'teal' : isMiss ? 'rose' : picked ? 'brand' : 'plain'
            return (
            <label
              key={index}
              className={`relative flex min-h-[3.75rem] cursor-pointer items-center gap-4 rounded-xl px-4 py-3 text-[1.0625rem] transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-brand sm:px-5 ${OPTION[tone]} ${tone !== 'plain' ? '' : item.answered ? 'opacity-70' : 'hover:border-slate-500'}`}
            >
              <input
                className="absolute inset-0 size-full cursor-pointer appearance-none rounded-xl opacity-0 disabled:cursor-default"
                type="radio"
                name={`question-${item.id}`}
                value={index}
                checked={choice === index}
                onChange={() => setChoice(index)}
                required
              />
              <span aria-hidden="true" className={`grid size-8 shrink-0 place-items-center rounded-full text-[0.95rem] font-semibold ${BADGE[tone]}`}>{LETTERS[index]}</span>
              <span className="min-w-0 flex-1 break-words leading-6"><span className="sr-only">{LETTERS[index]}. </span>{option}</span>
              {picked && <span className="shrink-0 text-sm font-semibold text-indigo-700">Your pick</span>}
              {isAnswer && <ResultMark correct label="Correct answer" />}
              {isMiss && <ResultMark correct={false} label="Your answer" />}
            </label>
            )
          })}
        </fieldset>
        {!item.answered && (
          <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3">
            <Button type="submit" className="min-h-12 rounded-full px-6 text-base" disabled={!ready || pending}>
              <svg viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m5 12 5 5 9-10" /></svg>
              {pending ? 'Saving…' : exam ? 'Save answer' : 'Check answer'}
            </Button>
            <p className="text-slate-600">
              {!ready
                ? isMatching
                  ? hasDuplicatePairs
                    ? 'Pick a distinct match for each item.'
                    : 'Match every item to continue.'
                  : isEnumeration
                    ? 'Enter at least one item to continue.'
                    : isRubricOpen
                      ? 'Write your response before checking.'
                      : isFillInTheBlank || identification
                        ? 'Type your answer.'
                        : 'Pick one answer.'
                : exam
                  ? 'You can change it before saving.'
                  : 'You can change your answer until you check it.'}
            </p>
          </div>
        )}
        {exam && item.answered && (
          <p role="status" className="mt-5 rounded-xl border border-line bg-sunken p-4 text-sm text-slate-700">
            Answer saved. You will see whether it was right after you submit the exam.
          </p>
        )}
      </form>
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      </div>
      <div className="mt-6 xl:mt-0 xl:border-l xl:border-line xl:pl-10">
        {graded ? (
          <Feedback item={item} />
        ) : (
          <div className="hidden h-full flex-col justify-center gap-3 rounded-xl border border-dashed border-slate-300 p-6 text-slate-600 xl:flex">
            <p className="font-semibold text-ink">{exam ? 'Exam mode' : 'Where the answer comes from'}</p>
            <p className="text-sm leading-6">
              {exam
                ? 'Answers are checked when you submit the exam. Then every question shows its explanation and the cited passage.'
                : 'After you check your answer, the explanation and the exact passage it was taken from appear here, with a link into your reading.'}
            </p>
          </div>
        )}
      </div>
    </section>
  )
}

/** Check or cross badge; `label` adds visible text for screen readers and sighted users alike. */
function ResultMark({ correct, label }: { correct: boolean; label?: string }) {
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 text-xs font-semibold ${correct ? 'text-teal-800' : 'text-rose-800'}`}>
      <span className={`grid size-5 place-items-center rounded-full text-white ${correct ? 'bg-teal-600' : 'bg-rose-600'}`} aria-hidden="true">
        <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="size-3">
          {correct ? <path d="m3.5 8.5 3 3 6-7" /> : <path d="m4.5 4.5 7 7m0-7-7 7" />}
        </svg>
      </span>
      {label && <span className="sr-only sm:not-sr-only">{label}</span>}
    </span>
  )
}

export function Feedback({ item }: { item: AttemptItem }) {
  const [reason, setReason] =
    useState<components['schemas']['ReportInput']['reason']>('wrong_answer')
  const report = useMutation({
    mutationFn: async () => {
      const { error } = await api.POST('/api/v1/reports', {
        body: { questionId: item.questionId!, reason },
      })
      if (error) throw error
    },
  })
  if (!item.feedback) return null
  const feedback = item.feedback
  const isEnumFeedback =
    item.questionType === 'enumeration' &&
    (!!feedback.expectedItems?.length || feedback.scoreFraction !== undefined)
  const isRubricFeedback = Boolean(feedback.rubricFeedback || feedback.rubricPoints?.length)
  const enumFraction = feedback.scoreFraction ?? item.scoreFraction ?? 0
  const enumPercent = Math.round(enumFraction * 100)
  const expectedCount = feedback.expectedItems?.length ?? item.requiredCount ?? 0
  const matchedCount = feedback.matchedItems?.length ?? 0
  const rubricFraction = feedback.scoreFraction ?? item.scoreFraction ?? 0
  const rubricPercent = Math.round(rubricFraction * 100)
  const isPartial =
    (isEnumFeedback && !item.isCorrect && enumFraction > 0) ||
    (isRubricFeedback && !item.isCorrect && rubricFraction > 0)
  const verdict = isEnumFeedback
    ? item.isCorrect
      ? `Correct. ${matchedCount} of ${expectedCount} items (${enumPercent}%)`
      : isPartial
        ? `Partial credit: ${matchedCount} of ${expectedCount} items (${enumPercent}%)`
        : `Not quite. ${matchedCount} of ${expectedCount} items (${enumPercent}%)`
    : isRubricFeedback
      ? item.isCorrect
        ? `Strong response (${rubricPercent}%)`
        : isPartial
          ? `Partial credit (${rubricPercent}%)`
          : `Needs review (${rubricPercent}%)`
      : item.isCorrect
        ? 'Correct.'
        : feedback.correctPairs?.length
          ? 'Not quite. Review the correct pairs below.'
          : feedback.correctOrder?.length
            ? 'Not quite. Review the correct order below.'
            : feedback.acceptedAnswers?.length
              ? `Not quite. Accepted answers: ${feedback.acceptedAnswers.join(', ')}.`
              : `Not quite. The answer is ${LETTERS[feedback.correctChoice]}, ${item.choices[feedback.correctChoice]}.`
  const feedbackSpeechText = [
    verdict,
    feedback.rubricFeedback ?? '',
    feedback.explanation,
    feedback.quote ? `Source quote: ${feedback.quote}` : '',
  ]
    .filter(Boolean)
    .join(' ')
  return (
    <div className="space-y-4">
      <div
        role="status"
        className={`rounded-xl border p-4 sm:p-5 ${
          item.isCorrect
            ? 'border-teal-200 bg-teal-50 text-teal-950'
            : isPartial
              ? 'border-amber-200 bg-amber-50 text-amber-950'
              : 'border-rose-200 bg-rose-50 text-rose-950'
        }`}
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <p className="flex min-w-0 flex-1 items-start gap-2 text-lg font-semibold">
            <span className="mt-1"><ResultMark correct={!!item.isCorrect} /></span>
            <span>{verdict}</span>
          </p>
          <ListenButton
            title="Answer explanation"
            text={feedbackSpeechText}
            compact
            ariaLabel="Listen to feedback and explanation"
            className="shrink-0"
          />
        </div>
        {isEnumFeedback && (
          <div className="mt-3 space-y-2.5 rounded-lg bg-white/75 p-3 text-sm text-slate-900">
            {!!feedback.matchedItems?.length && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">
                  Matched
                </p>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {feedback.matchedItems.map((label, idx) => (
                    <span
                      key={idx}
                      className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-900"
                    >
                      {label}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {!!feedback.missingItems?.length && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-amber-900">
                  Missing
                </p>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {feedback.missingItems.map((label, idx) => (
                    <span
                      key={idx}
                      className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-900"
                    >
                      {label}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {!!feedback.extraItems?.length && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Unmatched
                </p>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {feedback.extraItems.map((label, idx) => (
                    <span
                      key={idx}
                      className="rounded-full bg-slate-200/80 px-2.5 py-0.5 text-xs font-medium text-slate-700"
                    >
                      {label}
                    </span>
                  ))}
                </div>
              </div>
            )}
            {item.enumerationOrdered && !item.isCorrect && !!feedback.expectedItems?.length && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Expected order
                </p>
                <ol className="mt-1 list-decimal space-y-0.5 pl-5 text-xs text-slate-700">
                  {feedback.expectedItems.map((label, idx) => (
                    <li key={idx}>{label}</li>
                  ))}
                </ol>
              </div>
            )}
          </div>
        )}
        {!!feedback.correctPairs?.length && (
          <div className="mt-3 rounded-lg bg-white/70 p-3 text-sm">
            <p className="font-semibold">Correct pairs</p>
            <ul className="mt-1.5 space-y-1">
              {feedback.correctPairs.map((pair, idx) => (
                <li key={idx} className="flex flex-wrap items-baseline gap-2">
                  <span className="font-medium">{pair.left}</span>
                  <span aria-hidden="true" className="text-slate-500">→</span>
                  <span>{pair.right}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {!!feedback.correctOrder?.length && (
          <div className="mt-3 rounded-lg bg-white/70 p-3 text-sm">
            <p className="font-semibold">Correct order</p>
            <ol className="mt-1.5 list-decimal space-y-1 pl-5">
              {feedback.correctOrder.map((step, idx) => (
                <li key={idx}>{step}</li>
              ))}
            </ol>
          </div>
        )}
        {isRubricFeedback && (
          <div className="mt-3 space-y-3 rounded-lg bg-white/80 p-3.5 text-sm text-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Rubric assessment
              </p>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold tabular-nums ${
                  item.isCorrect
                    ? 'bg-teal-100 text-teal-900'
                    : rubricFraction > 0
                      ? 'bg-amber-100 text-amber-900'
                      : 'bg-rose-100 text-rose-900'
                }`}
              >
                {rubricPercent}%
              </span>
            </div>
            {feedback.aiGradingUncertain && (
              <p
                role="note"
                className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-medium leading-5 text-amber-950"
              >
                AI grading uncertain — compare your response carefully with the rubric points and
                cited passage.
              </p>
            )}
            {feedback.rubricFeedback && (
              <p className="leading-6 text-slate-800">{feedback.rubricFeedback}</p>
            )}
            {!!feedback.rubricPoints?.length && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Key rubric points from the source
                </p>
                <ul className="mt-1.5 space-y-1.5">
                  {feedback.rubricPoints.map((point, idx) => (
                    <li key={idx} className="flex items-start gap-2 text-slate-800">
                      <span
                        aria-hidden="true"
                        className="mt-1.5 size-1.5 shrink-0 rounded-full bg-teal-600"
                      />
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
        <p className="mt-2 leading-6">{feedback.explanation}</p>
        {isWorked(item.kind) && <p className="mt-2 text-sm font-medium">{WORKED_NOTE}</p>}
      </div>
      <details>
        <summary className="inline-flex min-h-9 cursor-pointer items-center font-semibold text-indigo-700">
          Show source passage
        </summary>
        <div className="mt-3">
          {feedback.sourceLabel && <p className="mb-2 text-xs font-semibold text-slate-600">{feedback.sourceLabel}</p>}
          <SourcePassage
            paragraphId={feedback.paragraphId}
            passage={feedback.passage}
            quote={feedback.quote}
          />
          {item.source && (
            <div className="mt-3">
              <ReadingLink source={item.source} quote={feedback.quote} />
            </div>
          )}
        </div>
      </details>
      {item.questionId && (
        <details className="px-1">
          <summary className="inline-flex min-h-9 cursor-pointer items-center text-sm font-semibold text-slate-600">Report a problem</summary>
          <form
            className="mt-3 flex flex-wrap items-end gap-3"
            onSubmit={(event) => {
              event.preventDefault()
              report.mutate()
            }}
          >
            <label className="text-sm">
              Issue
              <select
                className={inputClass}
                value={reason}
                disabled={report.isSuccess}
                onChange={(event) =>
                  setReason(event.target.value as components['schemas']['ReportInput']['reason'])
                }
              >
                <option value="wrong_answer">Answer seems incorrect</option>
                <option value="unsupported_source">Source does not support the answer</option>
                <option value="unclear_question">Question is unclear</option>
              </select>
            </label>
            <Button
              variant="secondary"
              type="submit"
              disabled={report.isPending || report.isSuccess}
            >
              {report.isSuccess ? 'Reported' : 'Send report'}
            </Button>
            {report.isError && (
              <p role="alert" className="text-sm text-red-700">
                {errorMessage(report.error)}
              </p>
            )}
          </form>
        </details>
      )}
    </div>
  )
}
