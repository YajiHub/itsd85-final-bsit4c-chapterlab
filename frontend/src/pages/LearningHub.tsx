import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '../components/Button'
import { ListenButton } from '../components/ListenButton'
import { LoadError } from '../components/LoadError'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import {
  useBookmarks,
  useDeleteBookmark,
  useDeleteStudyPlan,
  useFlashcards,
  useMasterReviewer,
  useMastery,
  useStartAdaptivePractice,
  useStudyPlans,
  useUpsertStudyPlan,
  type ConceptMasteryOut,
  type DimensionEvidence,
  type LessonMastery,
} from '../lib/learning'
import { cardClass, inputClass, linkClass, plural } from '../lib/styles'

type TabId = 'mastery' | 'reviewer' | 'flashcards' | 'bookmarks' | 'planner'

const TABS: { id: TabId; label: string }[] = [
  { id: 'mastery', label: 'Mastery' },
  { id: 'reviewer', label: 'Master reviewer' },
  { id: 'flashcards', label: 'Flashcards' },
  { id: 'bookmarks', label: 'Bookmarks' },
  { id: 'planner', label: 'Study planner' },
]

function PaginationBar({
  page,
  totalItems,
  pageSize,
  onPageChange,
  label = 'items',
}: {
  page: number
  totalItems: number
  pageSize: number
  onPageChange: (nextPage: number) => void
  label?: string
}) {
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize))
  if (totalPages <= 1) return null
  const safePage = Math.min(Math.max(1, page), totalPages)
  const start = (safePage - 1) * pageSize + 1
  const end = Math.min(totalItems, safePage * pageSize)

  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3 text-xs text-slate-600">
      <span className="tabular-nums">
        Showing {start}–{end} of {totalItems} {label}
      </span>
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant="secondary"
          className="!min-h-8 !px-3 text-xs"
          disabled={safePage <= 1}
          onClick={() => onPageChange(safePage - 1)}
        >
          Previous
        </Button>
        <span className="tabular-nums font-medium text-ink">
          Page {safePage} / {totalPages}
        </span>
        <Button
          type="button"
          variant="secondary"
          className="!min-h-8 !px-3 text-xs"
          disabled={safePage >= totalPages}
          onClick={() => onPageChange(safePage + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  )
}

const LEVEL_STYLES: Record<LessonMastery['level'], string> = {
  new: 'border-slate-300 bg-sunken text-slate-700',
  developing: 'border-amber-300 bg-amber-50 text-amber-900',
  proficient: 'border-sky-300 bg-sky-50 text-sky-900',
  mastered: 'border-emerald-300 bg-emerald-50 text-emerald-900',
}

type ConceptFilterId = 'all' | 'developing' | 'missing' | 'proficient' | 'mastered'

const CONCEPT_STATUS_META: Record<
  ConceptMasteryOut['status'],
  { label: string; badgeClass: string }
> = {
  not_assessed: {
    label: 'Not assessed',
    badgeClass: 'border-dashed border-slate-300 bg-sunken text-slate-700',
  },
  developing: {
    label: 'Developing',
    badgeClass: 'border-amber-300 bg-amber-50 text-amber-900',
  },
  proficient: {
    label: 'Proficient',
    badgeClass: 'border-teal-300 bg-teal-50 text-teal-900',
  },
  mastered: {
    label: 'Mastered',
    badgeClass: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  },
}

const DIMENSION_LABELS: Record<DimensionEvidence['dimension'], string> = {
  recall: 'Recall',
  enumeration: 'Enumeration',
  understanding: 'Understanding',
  differentiation: 'Differentiation',
  application: 'Application',
  analysis: 'Analysis',
}

const DIMENSION_CHIP_STYLES: Record<DimensionEvidence['status'], string> = {
  not_assessed: 'border-dashed border-slate-300 bg-sunken/70 text-slate-600',
  developing: 'border-amber-300 bg-amber-50 text-amber-900',
  proficient: 'border-teal-300 bg-teal-50 text-teal-900',
  mastered: 'border-emerald-300 bg-emerald-50 text-emerald-900',
}

function formatReviewDate(iso: string) {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}

function formatKind(kind: string) {
  return kind.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())
}

function defaultTargetDate() {
  const date = new Date()
  date.setDate(date.getDate() + 7)
  return date.toISOString().slice(0, 10)
}

export default function LearningHub() {
  const [tab, setTab] = useState<TabId>('mastery')
  const [reviewerLessonId, setReviewerLessonId] = useState('')
  const mastery = useMastery()
  const lessons = mastery.data?.lessons ?? []

  function openMasterReviewer(lessonId = '') {
    setReviewerLessonId(lessonId)
    setTab('reviewer')
  }

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Learning hub" />
      <p className="mb-6 max-w-2xl text-sm leading-relaxed text-slate-600">
        Mastery by lesson, weak-area master reviewer, adaptive practice, flashcards, bookmarks and your study plan.
      </p>

      <div role="tablist" aria-label="Learning hub sections" className="mb-6 flex flex-wrap gap-2 border-b border-line pb-3">
        {TABS.map((t) => {
          const active = tab === t.id
          return (
            <button
              key={t.id}
              type="button"
              role="tab"
              id={`tab-${t.id}`}
              aria-selected={active}
              aria-controls={`panel-${t.id}`}
              onClick={() => setTab(t.id)}
              className={`min-h-10 rounded-lg px-4 py-2 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                active
                  ? 'bg-brand text-on-brand'
                  : 'border border-line bg-surface text-slate-700 hover:bg-sunken'
              }`}
            >
              {t.label}
            </button>
          )
        })}
      </div>

      {tab === 'mastery' && <MasteryPanel mastery={mastery} onOpenReviewer={openMasterReviewer} />}
      {tab === 'reviewer' && (
        <MasterReviewerPanel
          lessons={lessons}
          lessonId={reviewerLessonId}
          onLessonChange={setReviewerLessonId}
        />
      )}
      {tab === 'flashcards' && <FlashcardsPanel lessons={lessons} />}
      {tab === 'bookmarks' && <BookmarksPanel />}
      {tab === 'planner' && <PlannerPanel lessons={lessons} />}
    </div>
  )
}

function MasteryPanel({
  mastery,
  onOpenReviewer,
}: {
  mastery: ReturnType<typeof useMastery>
  onOpenReviewer: (lessonId?: string) => void
}) {
  const [selectedLessonId, setSelectedLessonId] = useState('')
  const [lessonPage, setLessonPage] = useState(1)
  const [weakQPage, setWeakQPage] = useState(1)
  const startAdaptive = useStartAdaptivePractice()

  if (mastery.isPending) {
    return (
      <section id="panel-mastery" role="tabpanel" aria-labelledby="tab-mastery" className={`p-6 ${cardClass}`}>
        <Spinner label="Loading mastery overview…" />
      </section>
    )
  }

  if (mastery.isError) {
    return (
      <LoadError
        error={mastery.error}
        thing="Mastery overview"
        onRetry={() => mastery.refetch()}
        back={{ to: '/', label: 'Back to dashboard' }}
      />
    )
  }

  const data = mastery.data
  const hasQuestions = data.lessons.some((l) => l.questionCount > 0)
  const LESSON_PAGE_SIZE = 6
  const WEAK_Q_PAGE_SIZE = 6
  const safeLessonPage = Math.min(
    lessonPage,
    Math.max(1, Math.ceil(data.lessons.length / LESSON_PAGE_SIZE)),
  )
  const pagedLessons = data.lessons.slice(
    (safeLessonPage - 1) * LESSON_PAGE_SIZE,
    safeLessonPage * LESSON_PAGE_SIZE,
  )
  const safeWeakQPage = Math.min(
    weakQPage,
    Math.max(1, Math.ceil(data.weakQuestions.length / WEAK_Q_PAGE_SIZE)),
  )
  const pagedWeakQuestions = data.weakQuestions.slice(
    (safeWeakQPage - 1) * WEAK_Q_PAGE_SIZE,
    safeWeakQPage * WEAK_Q_PAGE_SIZE,
  )

  function jumpTo(id: string) {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })
  }

  return (
    <section id="panel-mastery" role="tabpanel" aria-labelledby="tab-mastery" className="space-y-6">
      <nav aria-label="Mastery sections" className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => jumpTo('mastery-lessons')}
          className="inline-flex min-h-9 items-center rounded-full border border-line bg-surface px-3 text-xs font-medium text-ink transition-colors hover:bg-sunken"
        >
          Lessons ({data.lessons.length})
        </button>
        <button
          type="button"
          onClick={() => jumpTo('mastery-concepts')}
          className="inline-flex min-h-9 items-center rounded-full border border-line bg-surface px-3 text-xs font-medium text-ink transition-colors hover:bg-sunken"
        >
          Concepts ({(data.concepts ?? []).length})
        </button>
        {data.weakQuestions.length > 0 && (
          <button
            type="button"
            onClick={() => jumpTo('mastery-weak-questions')}
            className="inline-flex min-h-9 items-center rounded-full border border-line bg-surface px-3 text-xs font-medium text-ink transition-colors hover:bg-sunken"
          >
            Weak questions ({data.weakQuestions.length})
          </button>
        )}
        <button
          type="button"
          onClick={() => onOpenReviewer(selectedLessonId)}
          className="ml-auto inline-flex min-h-9 items-center rounded-full border border-brand/40 bg-brand/10 px-3.5 text-xs font-semibold text-brand transition-colors hover:bg-brand/20"
        >
          Open weak-area master reviewer →
        </button>
      </nav>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className={`p-5 ${cardClass}`}>
          <p className="text-xs font-medium text-slate-600">Overall accuracy</p>
          <p className="mt-1 text-3xl font-semibold tabular-nums text-ink">
            {data.overallAccuracyPct !== null ? `${Math.round(data.overallAccuracyPct)}%` : '—'}
          </p>
        </div>
        <div className={`p-5 ${cardClass}`}>
          <p className="text-xs font-medium text-slate-600">Total answered</p>
          <p className="mt-1 text-3xl font-semibold tabular-nums text-ink">{data.totalAnswered.toLocaleString()}</p>
        </div>
        <div className={`p-5 ${cardClass}`}>
          <p className="text-xs font-medium text-slate-600">Total correct</p>
          <p className="mt-1 text-3xl font-semibold tabular-nums text-ink">{data.totalCorrect.toLocaleString()}</p>
        </div>
      </div>

      <div className={`p-6 ${cardClass}`}>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold text-ink">Adaptive practice</h2>
            <p className="mt-1 text-sm text-slate-600">
              Focuses on due cards, frequently missed questions, and unseen items from your study packs.
            </p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <label className="block text-sm font-semibold text-ink">
              Lesson filter
              <select
                aria-label="Adaptive practice lesson filter"
                value={selectedLessonId}
                onChange={(e) => setSelectedLessonId(e.target.value)}
                disabled={startAdaptive.isPending}
                className={`mt-1 ${inputClass} sm:w-56`}
              >
                <option value="">All lessons</option>
                {data.lessons.map((lesson) => (
                  <option key={lesson.lessonId} value={lesson.lessonId}>
                    {lesson.title}
                  </option>
                ))}
              </select>
            </label>
            <Button
              type="button"
              variant="secondary"
              disabled={!hasQuestions}
              onClick={() => onOpenReviewer(selectedLessonId)}
            >
              Master reviewer
            </Button>
            <Button
              type="button"
              disabled={startAdaptive.isPending || !hasQuestions}
              onClick={() =>
                startAdaptive.mutate({
                  lessonId: selectedLessonId || null,
                  limit: 10,
                })
              }
            >
              {startAdaptive.isPending ? 'Starting…' : 'Start adaptive practice'}
            </Button>
          </div>
        </div>
        {startAdaptive.isError && (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {errorMessage(startAdaptive.error)}
          </p>
        )}
        {!hasQuestions && (
          <p className="mt-3 text-sm text-slate-600">
            Generate a study pack in one of your lessons first to unlock adaptive practice.{' '}
            <Link to="/lessons" className={linkClass}>
              Open lessons
            </Link>
            .
          </p>
        )}
      </div>

      {data.weakKinds.length > 0 && (
        <div className={`p-6 ${cardClass}`}>
          <h2 className="text-base font-semibold text-ink">Question types to reinforce</h2>
          <ul className="mt-3 flex flex-wrap gap-2">
            {data.weakKinds.map((wk) => (
              <li
                key={wk.kind}
                className="inline-flex items-center gap-2 rounded-full border border-line bg-sunken px-3.5 py-1.5 text-sm text-ink"
              >
                <span className="font-medium">{formatKind(wk.kind)}</span>
                <span className="tabular-nums text-xs text-slate-600">
                  {Math.round(wk.accuracyPct)}% ({wk.correct}/{wk.answered})
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div id="mastery-lessons" className={`scroll-mt-20 p-6 ${cardClass}`}>
        <h2 className="text-base font-semibold text-ink">Mastery by lesson</h2>
        {!data.lessons.length ? (
          <p className="mt-3 text-sm text-slate-600">
            No lessons yet.{' '}
            <Link to="/lessons/new" className={linkClass}>
              Create your first lesson
            </Link>
            .
          </p>
        ) : (
          <>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[36rem] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs font-semibold text-slate-600">
                    <th className="py-2.5 pr-4">Lesson</th>
                    <th className="py-2.5 pr-4">Level</th>
                    <th className="py-2.5 pr-4">Accuracy</th>
                    <th className="py-2.5 pr-4">Answered</th>
                    <th className="py-2.5">Cards</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {pagedLessons.map((lesson) => (
                    <tr key={lesson.lessonId}>
                      <td className="py-3 pr-4 font-medium text-ink">
                        <Link to={`/lessons/${lesson.lessonId}`} className={linkClass}>
                          {lesson.title}
                        </Link>
                      </td>
                      <td className="py-3 pr-4">
                        <span
                          className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${LEVEL_STYLES[lesson.level]}`}
                        >
                          {lesson.level}
                        </span>
                      </td>
                      <td className="py-3 pr-4 tabular-nums text-ink">
                        {lesson.accuracyPct !== null ? `${Math.round(lesson.accuracyPct)}%` : '—'}
                      </td>
                      <td className="py-3 pr-4 tabular-nums text-slate-700">
                        {lesson.answered} ({plural(lesson.questionCount, 'question')})
                      </td>
                      <td className="py-3 tabular-nums text-slate-700">
                        {lesson.dueCards} due · {lesson.masteredCards} mastered
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <PaginationBar
              page={safeLessonPage}
              totalItems={data.lessons.length}
              pageSize={LESSON_PAGE_SIZE}
              onPageChange={setLessonPage}
              label="lessons"
            />
          </>
        )}
      </div>

      <ConceptMasterySection
        concepts={data.concepts ?? []}
        lessons={data.lessons}
        hasLessons={data.lessons.length > 0}
      />

      {data.weakQuestions.length > 0 && (
        <div id="mastery-weak-questions" className={`scroll-mt-20 p-6 ${cardClass}`}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-ink">Weak questions</h2>
            <button
              type="button"
              onClick={() => onOpenReviewer(selectedLessonId)}
              className="text-xs font-semibold text-brand hover:underline"
            >
              Study all in master reviewer →
            </button>
          </div>
          <ul className="mt-3 divide-y divide-line">
            {pagedWeakQuestions.map((q) => (
              <li key={q.questionId} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-ink">{q.prompt}</p>
                  <p className="mt-0.5 text-xs text-slate-600">
                    {q.lessonTitle} · {plural(q.lapses, 'miss', 'misses')}
                  </p>
                </div>
                <Link to={`/packs/${q.packId}`} className={`${linkClass} shrink-0 text-sm`}>
                  Open pack
                </Link>
              </li>
            ))}
          </ul>
          <PaginationBar
            page={safeWeakQPage}
            totalItems={data.weakQuestions.length}
            pageSize={WEAK_Q_PAGE_SIZE}
            onPageChange={setWeakQPage}
            label="weak questions"
          />
        </div>
      )}
    </section>
  )
}

function ConceptMasterySection({
  concepts,
  lessons,
  hasLessons,
}: {
  concepts: ConceptMasteryOut[]
  lessons: LessonMastery[]
  hasLessons: boolean
}) {
  const [filter, setFilter] = useState<ConceptFilterId>('all')
  const [lessonFilter, setLessonFilter] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const PAGE_SIZE = 8

  if (!concepts.length && !hasLessons) {
    return null
  }

  const scoped = concepts.filter((c) => {
    if (lessonFilter && c.lessonId !== lessonFilter) return false
    if (search.trim()) {
      const q = search.trim().toLowerCase()
      if (!c.conceptName.toLowerCase().includes(q) && !c.lessonTitle.toLowerCase().includes(q)) {
        return false
      }
    }
    return true
  })

  const counts: Record<ConceptFilterId, number> = {
    all: scoped.length,
    developing: scoped.filter((c) => c.status === 'developing').length,
    missing: scoped.filter((c) => c.missingDimensions.length > 0).length,
    proficient: scoped.filter((c) => c.status === 'proficient').length,
    mastered: scoped.filter((c) => c.status === 'mastered').length,
  }

  const filterOptions: { id: ConceptFilterId; label: string }[] = [
    { id: 'all', label: 'All' },
    { id: 'developing', label: 'Developing' },
    { id: 'missing', label: 'Missing dimensions' },
    { id: 'proficient', label: 'Proficient' },
    { id: 'mastered', label: 'Mastered' },
  ]

  const visibleConcepts = scoped.filter((c) => {
    if (filter === 'all') return true
    if (filter === 'developing') return c.status === 'developing'
    if (filter === 'missing') return c.missingDimensions.length > 0
    if (filter === 'proficient') return c.status === 'proficient'
    return c.status === 'mastered'
  })

  const totalPages = Math.max(1, Math.ceil(visibleConcepts.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const pagedConcepts = visibleConcepts.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)

  return (
    <div id="mastery-concepts" className={`scroll-mt-20 p-5 sm:p-6 ${cardClass}`}>
      <div className="min-w-0">
        <h2 className="text-base font-semibold text-ink">Concept &amp; dimension mastery</h2>
        <p className="mt-1 text-xs leading-relaxed text-slate-600">
          Tracks every examinable concept across applicable dimensions. Unassessed dimensions stay marked separately until you demonstrate retrieval.
        </p>
      </div>

      {!concepts.length ? (
        <p className="mt-4 rounded-xl border border-dashed border-line bg-sunken/60 p-4 text-sm text-slate-600">
          Your current study packs were generated before concept blueprints. Generate a new study pack in any lesson to unlock concept-by-dimension mastery tracking.
        </p>
      ) : (
        <>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <label className="block text-xs font-semibold text-slate-700">
              Filter by lesson
              <select
                aria-label="Concept mastery lesson filter"
                value={lessonFilter}
                onChange={(e) => {
                  setLessonFilter(e.target.value)
                  setPage(1)
                }}
                className={`mt-1 ${inputClass}`}
              >
                <option value="">All lessons</option>
                {lessons.map((l) => (
                  <option key={l.lessonId} value={l.lessonId}>
                    {l.title}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-xs font-semibold text-slate-700">
              Search concepts
              <input
                type="search"
                aria-label="Search concepts"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value)
                  setPage(1)
                }}
                placeholder="Type a topic or keyword…"
                className={`mt-1 ${inputClass}`}
              />
            </label>
          </div>

          <div
            role="group"
            aria-label="Filter concepts by mastery status"
            className="mt-3 flex flex-wrap gap-2"
          >
            {filterOptions.map((opt) => {
              const active = filter === opt.id
              return (
                <button
                  key={opt.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => {
                    setFilter(opt.id)
                    setPage(1)
                  }}
                  className={`inline-flex min-h-9 items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
                    active
                      ? 'border-brand bg-brand text-on-brand'
                      : 'border-line bg-surface text-slate-700 hover:bg-sunken'
                  }`}
                >
                  <span>{opt.label}</span>
                  <span
                    className={`tabular-nums ${active ? 'text-on-brand/85' : 'text-slate-500'}`}
                  >
                    {counts[opt.id]}
                  </span>
                </button>
              )
            })}
          </div>

          {!visibleConcepts.length ? (
            <p className="mt-4 text-sm text-slate-600">
              No concepts match this filter right now.
            </p>
          ) : (
            <>
              <ul className="mt-4 space-y-3">
                {pagedConcepts.map((concept) => {
                const statusMeta = CONCEPT_STATUS_META[concept.status]
                const applicableDims = concept.dimensions.filter((d) => d.applicable)
                const metadata: string[] = []
                if (concept.unaidedRecallPct !== null && concept.unaidedRecallPct !== undefined) {
                  metadata.push(`Unaided recall: ${Math.round(concept.unaidedRecallPct)}%`)
                }
                if (
                  concept.enumerationCompletenessPct !== null &&
                  concept.enumerationCompletenessPct !== undefined
                ) {
                  metadata.push(
                    `Enumeration: ${Math.round(concept.enumerationCompletenessPct)}%`,
                  )
                }
                if (concept.nextReviewAt) {
                  metadata.push(`Next review: ${formatReviewDate(concept.nextReviewAt)}`)
                }

                return (
                  <li
                    key={`${concept.lessonId}:${concept.conceptId}`}
                    className="rounded-xl border border-line bg-surface p-4"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1">
                        <p className="break-words text-sm font-semibold text-ink">
                          {concept.conceptName}
                        </p>
                        <p className="mt-0.5 text-xs text-slate-600">
                          <Link to={`/lessons/${concept.lessonId}`} className={linkClass}>
                            {concept.lessonTitle}
                          </Link>
                        </p>
                      </div>
                      <span
                        className={`inline-flex shrink-0 items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${statusMeta.badgeClass}`}
                      >
                        {statusMeta.label}
                      </span>
                    </div>

                    {applicableDims.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {applicableDims.map((dim) => {
                          const label = DIMENSION_LABELS[dim.dimension]
                          const chipText =
                            dim.status === 'not_assessed' || dim.accuracyPct === null || dim.accuracyPct === undefined
                              ? `${label} · Not assessed`
                              : dim.status === 'mastered'
                                ? `✓ ${label} · ${Math.round(dim.accuracyPct)}%`
                                : `${label} · ${Math.round(dim.accuracyPct)}%`
                          return (
                            <span
                              key={dim.dimension}
                              className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-medium tabular-nums ${DIMENSION_CHIP_STYLES[dim.status]}`}
                            >
                              {chipText}
                            </span>
                          )
                        })}
                      </div>
                    )}

                    {metadata.length > 0 && (
                      <p className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-xs tabular-nums text-slate-600">
                        {metadata.map((entry) => (
                          <span key={entry}>{entry}</span>
                        ))}
                      </p>
                    )}
                  </li>
                )
              })}
              </ul>
              <PaginationBar
                page={safePage}
                totalItems={visibleConcepts.length}
                pageSize={PAGE_SIZE}
                onPageChange={setPage}
                label="concepts"
              />
            </>
          )}
        </>
      )}
    </div>
  )
}

function MasterReviewerPanel({
  lessons,
  lessonId,
  onLessonChange,
}: {
  lessons: LessonMastery[]
  lessonId: string
  onLessonChange: (next: string) => void
}) {
  const reviewer = useMasterReviewer(lessonId || null)
  const startAdaptive = useStartAdaptivePractice()
  const [section, setSection] = useState<'all' | 'concepts' | 'questions' | 'rapid'>('all')
  const [conceptPage, setConceptPage] = useState(1)
  const [questionPage, setQuestionPage] = useState(1)
  const PAGE_SIZE = 6

  const pdfUrl = lessonId
    ? `/api/v1/learning/master-reviewer.pdf?lessonId=${encodeURIComponent(lessonId)}`
    : '/api/v1/learning/master-reviewer.pdf'

  const data = reviewer.data
  const concepts = data?.concepts ?? []
  const missedQuestions = data?.missedQuestions ?? []
  const rapidRevision = data?.rapidRevision ?? []

  const safeConceptPage = Math.min(conceptPage, Math.max(1, Math.ceil(concepts.length / PAGE_SIZE)))
  const pagedConcepts = concepts.slice((safeConceptPage - 1) * PAGE_SIZE, safeConceptPage * PAGE_SIZE)

  const safeQuestionPage = Math.min(
    questionPage,
    Math.max(1, Math.ceil(missedQuestions.length / PAGE_SIZE)),
  )
  const pagedQuestions = missedQuestions.slice(
    (safeQuestionPage - 1) * PAGE_SIZE,
    safeQuestionPage * PAGE_SIZE,
  )

  const audioSummary = data
    ? [
        data.title,
        ...concepts.slice(0, 8).map((c) => `${c.conceptName}. ${c.corePrinciple}`),
        ...rapidRevision.slice(0, 10),
      ]
        .filter(Boolean)
        .join('. ')
    : ''

  return (
    <section id="panel-reviewer" role="tabpanel" aria-labelledby="tab-reviewer" className="space-y-6">
      <div className={`p-5 sm:p-6 ${cardClass}`}>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold text-ink">Weak-area master reviewer</h2>
            <p className="mt-1 text-sm text-slate-600">
              Compiles your developing concepts, unassessed dimensions, frequently missed questions, and rapid-revision notes into one focused study sheet.
            </p>
          </div>
          <label className="block text-sm font-semibold text-ink sm:w-64">
            Lesson scope
            <select
              aria-label="Master reviewer lesson filter"
              value={lessonId}
              onChange={(e) => {
                onLessonChange(e.target.value)
                setConceptPage(1)
                setQuestionPage(1)
              }}
              className={`mt-1 ${inputClass}`}
            >
              <option value="">All lessons</option>
              {lessons.map((lesson) => (
                <option key={lesson.lessonId} value={lesson.lessonId}>
                  {lesson.title}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2.5">
          <a
            href={pdfUrl}
            download="chapterlab-master-reviewer.pdf"
            className="inline-flex min-h-10 items-center justify-center rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-on-brand transition-colors hover:opacity-95 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            Download PDF
          </a>
          <Button
            type="button"
            variant="secondary"
            disabled={startAdaptive.isPending || !lessons.some((l) => l.questionCount > 0)}
            onClick={() =>
              startAdaptive.mutate({
                lessonId: lessonId || null,
                limit: 15,
              })
            }
          >
            {startAdaptive.isPending ? 'Starting drill…' : 'Drill weak areas'}
          </Button>
          {audioSummary && (
            <ListenButton
              title={data?.title ?? 'Master reviewer'}
              text={audioSummary}
              ariaLabel="Listen to master reviewer summary"
            />
          )}
        </div>
        {startAdaptive.isError && (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {errorMessage(startAdaptive.error)}
          </p>
        )}
      </div>

      {reviewer.isPending ? (
        <div className={`p-6 ${cardClass}`}>
          <Spinner label="Compiling your weak-area master reviewer…" />
        </div>
      ) : reviewer.isError ? (
        <LoadError
          error={reviewer.error}
          thing="Master reviewer"
          onRetry={() => reviewer.refetch()}
          back={{ to: '/', label: 'Back to dashboard' }}
        />
      ) : !concepts.length && !missedQuestions.length && !rapidRevision.length ? (
        <div className={`p-6 text-sm text-slate-600 ${cardClass}`}>
          No weak areas detected yet for this scope. Generate study packs and complete a practice quiz or exam to populate your personalized master reviewer.
        </div>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className={`p-4 ${cardClass}`}>
              <p className="text-xs font-medium text-slate-600">Priority concepts</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-ink">{concepts.length}</p>
            </div>
            <div className={`p-4 ${cardClass}`}>
              <p className="text-xs font-medium text-slate-600">Missed questions</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-ink">{missedQuestions.length}</p>
            </div>
            <div className={`p-4 ${cardClass}`}>
              <p className="text-xs font-medium text-slate-600">Rapid revision points</p>
              <p className="mt-1 text-2xl font-semibold tabular-nums text-ink">{rapidRevision.length}</p>
            </div>
          </div>

          <div role="group" aria-label="Reviewer sections" className="flex flex-wrap gap-2">
            {(
              [
                { id: 'all', label: 'All sections' },
                { id: 'concepts', label: `Priority concepts (${concepts.length})` },
                { id: 'questions', label: `Missed questions (${missedQuestions.length})` },
                { id: 'rapid', label: `Rapid revision (${rapidRevision.length})` },
              ] as const
            ).map((opt) => {
              const active = section === opt.id
              return (
                <button
                  key={opt.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setSection(opt.id)}
                  className={`inline-flex min-h-9 items-center rounded-full border px-3.5 py-1 text-xs font-semibold transition-colors ${
                    active
                      ? 'border-brand bg-brand text-on-brand'
                      : 'border-line bg-surface text-slate-700 hover:bg-sunken'
                  }`}
                >
                  {opt.label}
                </button>
              )
            })}
          </div>

          {(section === 'all' || section === 'concepts') && concepts.length > 0 && (
            <div className={`p-5 sm:p-6 ${cardClass}`}>
              <h3 className="text-base font-semibold text-ink">Priority weak concepts</h3>
              <p className="mt-1 text-xs text-slate-600">
                Concepts you are still developing or have not yet been tested on across all dimensions.
              </p>
              <ul className="mt-4 space-y-4">
                {pagedConcepts.map((c) => {
                  const statusMeta = CONCEPT_STATUS_META[c.status]
                  return (
                    <li
                      key={`${c.lessonId}:${c.conceptId}`}
                      className="rounded-xl border border-line bg-surface p-4"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <p className="text-base font-semibold text-ink">{c.conceptName}</p>
                          <p className="mt-0.5 text-xs text-slate-600">
                            <Link to={`/lessons/${c.lessonId}`} className={linkClass}>
                              {c.lessonTitle}
                            </Link>
                            {c.packId && (
                              <>
                                {' · '}
                                <Link to={`/packs/${c.packId}`} className={linkClass}>
                                  Open study pack
                                </Link>
                              </>
                            )}
                          </p>
                        </div>
                        <span
                          className={`inline-flex shrink-0 items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${statusMeta.badgeClass}`}
                        >
                          {statusMeta.label}
                        </span>
                      </div>

                      {c.corePrinciple && (
                        <p className="mt-2.5 text-sm leading-relaxed text-slate-700">{c.corePrinciple}</p>
                      )}

                      {(c.essentialFacts?.length ?? 0) > 0 && (
                        <ul className="mt-2.5 list-disc space-y-1 pl-5 text-sm text-ink">
                          {(c.essentialFacts ?? []).map((fact, idx) => (
                            <li key={idx}>{fact}</li>
                          ))}
                        </ul>
                      )}

                      {(c.enumerations?.length ?? 0) > 0 && (
                        <div className="mt-3 space-y-2">
                          {(c.enumerations ?? []).map((en, idx) => (
                            <div
                              key={idx}
                              className="rounded-lg border border-indigo-200 bg-indigo-50/60 p-3 text-sm"
                            >
                              <p className="text-xs font-semibold uppercase tracking-wide text-brand">
                                Must memorize: {en.title}
                              </p>
                              <ul className="mt-1.5 list-disc space-y-0.5 pl-5 text-ink">
                                {en.items.map((item, j) => (
                                  <li key={j}>{item}</li>
                                ))}
                              </ul>
                            </div>
                          ))}
                        </div>
                      )}

                      {(c.commonConfusions?.length ?? 0) > 0 && (
                        <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-950">
                          <span className="font-semibold">Watch out: </span>
                          {(c.commonConfusions ?? []).join(' · ')}
                        </div>
                      )}

                      {(c.missingDimensions?.length ?? 0) > 0 && (
                        <p className="mt-2.5 text-xs text-slate-600">
                          Unassessed skills:{' '}
                          <span className="font-medium text-ink">
                            {(c.missingDimensions ?? []).map((d) => DIMENSION_LABELS[d]).join(', ')}
                          </span>
                        </p>
                      )}
                    </li>
                  )
                })}
              </ul>
              <PaginationBar
                page={safeConceptPage}
                totalItems={concepts.length}
                pageSize={PAGE_SIZE}
                onPageChange={setConceptPage}
                label="priority concepts"
              />
            </div>
          )}

          {(section === 'all' || section === 'questions') && missedQuestions.length > 0 && (
            <div className={`p-5 sm:p-6 ${cardClass}`}>
              <h3 className="text-base font-semibold text-ink">Frequently missed questions</h3>
              <p className="mt-1 text-xs text-slate-600">
                Review the exact answer, explanation, and source quote for questions you missed.
              </p>
              <ul className="mt-4 space-y-3">
                {pagedQuestions.map((q) => (
                  <li key={q.questionId} className="rounded-xl border border-line bg-surface p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <p className="min-w-0 flex-1 text-sm font-semibold text-ink">{q.prompt}</p>
                      <span className="shrink-0 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold tabular-nums text-amber-900">
                        {plural(q.lapses, 'miss', 'misses')}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">
                      {q.lessonTitle} ·{' '}
                      <Link to={`/packs/${q.packId}`} className={linkClass}>
                        Open pack
                      </Link>
                    </p>
                    {q.answer && (
                      <p className="mt-2.5 rounded-lg bg-sunken px-3 py-2 text-sm text-ink">
                        <span className="font-semibold text-brand">Answer: </span>
                        {q.answer}
                      </p>
                    )}
                    {q.explanation && (
                      <p className="mt-2 text-sm leading-relaxed text-slate-700">{q.explanation}</p>
                    )}
                    {q.quote && (
                      <blockquote className="mt-2 border-l-2 border-brand pl-3 text-xs italic leading-relaxed text-slate-600">
                        “{q.quote}”
                      </blockquote>
                    )}
                  </li>
                ))}
              </ul>
              <PaginationBar
                page={safeQuestionPage}
                totalItems={missedQuestions.length}
                pageSize={PAGE_SIZE}
                onPageChange={setQuestionPage}
                label="missed questions"
              />
            </div>
          )}

          {(section === 'all' || section === 'rapid') && rapidRevision.length > 0 && (
            <div className={`p-5 sm:p-6 ${cardClass}`}>
              <h3 className="text-base font-semibold text-ink">Rapid revision checklist</h3>
              <p className="mt-1 text-xs text-slate-600">
                High-yield takeaways pulled from the packs covering your weak areas.
              </p>
              <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-relaxed text-ink">
                {rapidRevision.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </section>
  )
}

function FlashcardsPanel({ lessons }: { lessons: LessonMastery[] }) {
  const [lessonId, setLessonId] = useState('')
  const [index, setIndex] = useState(0)
  const [revealed, setRevealed] = useState(false)

  const flashcards = useFlashcards({ lessonId: lessonId || null })
  const cards = flashcards.data ?? []
  const safeIndex = cards.length ? Math.min(index, cards.length - 1) : 0
  const current = cards[safeIndex]

  function handleLessonChange(nextLessonId: string) {
    setLessonId(nextLessonId)
    setIndex(0)
    setRevealed(false)
  }

  function step(delta: number) {
    if (!cards.length) return
    setIndex((prev) => {
      const clamped = Math.min(prev, cards.length - 1)
      return (clamped + delta + cards.length) % cards.length
    })
    setRevealed(false)
  }

  return (
    <section id="panel-flashcards" role="tabpanel" aria-labelledby="tab-flashcards" className="space-y-5">
      <div className={`p-5 ${cardClass}`}>
        <label className="block max-w-sm text-sm font-semibold text-ink">
          Filter by lesson
          <select
            aria-label="Flashcards lesson filter"
            value={lessonId}
            onChange={(e) => handleLessonChange(e.target.value)}
            className={`mt-1 ${inputClass}`}
          >
            <option value="">All lessons</option>
            {lessons.map((lesson) => (
              <option key={lesson.lessonId} value={lesson.lessonId}>
                {lesson.title}
              </option>
            ))}
          </select>
        </label>
      </div>

      {flashcards.isPending ? (
        <div className={`p-6 ${cardClass}`}>
          <Spinner label="Loading flashcards…" />
        </div>
      ) : flashcards.isError ? (
        <LoadError
          error={flashcards.error}
          thing="Flashcards"
          onRetry={() => flashcards.refetch()}
          back={{ to: '/', label: 'Back to dashboard' }}
        />
      ) : !current ? (
        <div className={`p-6 text-sm text-slate-600 ${cardClass}`}>
          No flashcards available for this selection yet. Generate a study pack first to study flashcards.
        </div>
      ) : (
        <div className="space-y-4">
          <div
            role="button"
            tabIndex={0}
            aria-pressed={revealed}
            onClick={() => setRevealed((r) => !r)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                setRevealed((r) => !r)
              }
            }}
            className={`cursor-pointer select-none p-6 transition-all hover:border-brand/60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand sm:p-8 ${cardClass}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
              <span>
                {current.lessonTitle} · {current.packTitle}
              </span>
              <span className="font-semibold tabular-nums">
                {safeIndex + 1} of {cards.length}
              </span>
            </div>

            <div className="mt-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-block rounded-full border border-line bg-sunken px-2.5 py-0.5 text-xs font-semibold capitalize text-slate-700">
                  {current.kind}
                </span>
                <ListenButton
                  title={`${current.packTitle} — Flashcard`}
                  text={current.front}
                  compact
                  ariaLabel="Listen to flashcard front"
                />
              </div>
              <p className="mt-3 text-lg font-semibold leading-relaxed text-ink">{current.front}</p>
            </div>

            {revealed && (
              <div className="mt-5 rounded-xl border border-line bg-sunken p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">Answer</p>
                  <ListenButton
                    title={`${current.packTitle} — Flashcard answer`}
                    text={[current.back, current.quote ? `Source quote: ${current.quote}` : ''].filter(Boolean).join('. ')}
                    compact
                    ariaLabel="Listen to flashcard answer"
                  />
                </div>
                <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-ink">{current.back}</p>
                {current.quote && (
                  <blockquote className="mt-3 border-l-2 border-brand pl-3 text-xs italic leading-relaxed text-slate-700">
                    “{current.quote}”
                  </blockquote>
                )}
                {current.sourceLabel && (
                  <p className="mt-2 text-xs text-slate-600">Source: {current.sourceLabel}</p>
                )}
              </div>
            )}

            <p className="mt-5 text-xs font-medium text-slate-500">
              {revealed ? 'Tap card to flip back' : 'Tap card to flip'}
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <Button variant="primary" onClick={() => setRevealed((r) => !r)}>
              {revealed ? 'Hide answer' : 'Reveal answer'}
            </Button>
            <div className="flex gap-2">
              <Button variant="secondary" disabled={cards.length <= 1} onClick={() => step(-1)}>
                Previous
              </Button>
              <Button variant="secondary" disabled={cards.length <= 1} onClick={() => step(1)}>
                Next
              </Button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

function BookmarksPanel() {
  const bookmarks = useBookmarks()
  const remove = useDeleteBookmark()
  const [page, setPage] = useState(1)
  const PAGE_SIZE = 8

  if (bookmarks.isPending) {
    return (
      <section id="panel-bookmarks" role="tabpanel" aria-labelledby="tab-bookmarks" className={`p-6 ${cardClass}`}>
        <Spinner label="Loading bookmarks…" />
      </section>
    )
  }

  if (bookmarks.isError) {
    return (
      <LoadError
        error={bookmarks.error}
        thing="Bookmarks"
        onRetry={() => bookmarks.refetch()}
        back={{ to: '/', label: 'Back to dashboard' }}
      />
    )
  }

  const items = bookmarks.data
  const safePage = Math.min(page, Math.max(1, Math.ceil(items.length / PAGE_SIZE)))
  const pagedItems = items.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)

  return (
    <section id="panel-bookmarks" role="tabpanel" aria-labelledby="tab-bookmarks" className={`p-6 ${cardClass}`}>
      <h2 className="text-base font-semibold text-ink">Bookmarked questions</h2>
      {remove.isError && (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {errorMessage(remove.error)}
        </p>
      )}
      {!items.length ? (
        <p className="mt-3 text-sm text-slate-600">
          No bookmarked questions yet. Save tricky questions during practice or review to revisit them here.
        </p>
      ) : (
        <>
          <ul className="mt-4 divide-y divide-line">
            {pagedItems.map((b) => (
              <li key={b.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-ink">{b.prompt}</p>
                  <p className="mt-1 text-xs text-slate-600">
                    {b.lessonTitle} · {b.packTitle}
                  </p>
                  {b.note && (
                    <p className="mt-2 rounded-lg bg-sunken px-3 py-2 text-xs text-slate-700">{b.note}</p>
                  )}
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <Link to={`/packs/${b.packId}`} className={`${linkClass} text-sm`}>
                    Open pack
                  </Link>
                  <Button
                    variant="danger"
                    className="!min-h-9 !px-3 text-xs"
                    disabled={remove.isPending}
                    onClick={() => remove.mutate(b.questionId)}
                  >
                    Remove
                  </Button>
                </div>
              </li>
            ))}
          </ul>
          <PaginationBar
            page={safePage}
            totalItems={items.length}
            pageSize={PAGE_SIZE}
            onPageChange={setPage}
            label="bookmarks"
          />
        </>
      )}
    </section>
  )
}

function PlannerPanel({ lessons }: { lessons: LessonMastery[] }) {
  const plans = useStudyPlans()
  const savePlan = useUpsertStudyPlan()
  const removePlan = useDeleteStudyPlan()
  const startAdaptive = useStartAdaptivePractice()

  const [lessonId, setLessonId] = useState('')
  const [targetDate, setTargetDate] = useState(defaultTargetDate)
  const [dailyGoal, setDailyGoal] = useState(10)
  const [formError, setFormError] = useState<string>()

  const effectiveLessonId = lessonId || lessons[0]?.lessonId || ''

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!effectiveLessonId) {
      setFormError('Choose a lesson first.')
      return
    }
    if (!targetDate) {
      setFormError('Choose a target date.')
      return
    }
    setFormError(undefined)
    savePlan.mutate({
      lessonId: effectiveLessonId,
      targetDate,
      dailyGoal: Math.max(1, Math.min(100, Number(dailyGoal) || 10)),
    })
  }

  return (
    <section id="panel-planner" role="tabpanel" aria-labelledby="tab-planner" className="space-y-6">
      <div className={`p-6 ${cardClass}`}>
        <h2 className="text-base font-semibold text-ink">Set a study goal</h2>
        <p className="mt-1 text-sm text-slate-600">
          Set an exam or target date for a lesson to track your daily question pace, due review cards, and jump straight into today&apos;s adaptive practice.
        </p>
        {!lessons.length ? (
          <p className="mt-3 text-sm text-slate-600">
            Create a lesson first to set a target exam or study date.{' '}
            <Link to="/lessons/new" className={linkClass}>
              New lesson
            </Link>
            .
          </p>
        ) : (
          <form onSubmit={handleSubmit} className="mt-4 grid gap-4 sm:grid-cols-4 sm:items-end" noValidate>
            <div className="sm:col-span-2">
              <label htmlFor="planner-lesson" className="block text-sm font-semibold text-ink">
                Lesson
              </label>
              <select
                id="planner-lesson"
                value={effectiveLessonId}
                onChange={(e) => setLessonId(e.target.value)}
                disabled={savePlan.isPending}
                className={`mt-1 ${inputClass}`}
              >
                {lessons.map((lesson) => (
                  <option key={lesson.lessonId} value={lesson.lessonId}>
                    {lesson.title}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="planner-target-date" className="block text-sm font-semibold text-ink">
                Target date
              </label>
              <input
                id="planner-target-date"
                type="date"
                value={targetDate}
                onChange={(e) => setTargetDate(e.target.value)}
                disabled={savePlan.isPending}
                className={`mt-1 ${inputClass}`}
              />
            </div>
            <div>
              <label htmlFor="planner-daily-goal" className="block text-sm font-semibold text-ink">
                Daily goal
              </label>
              <input
                id="planner-daily-goal"
                type="number"
                min={1}
                max={100}
                value={dailyGoal}
                onChange={(e) => setDailyGoal(Number(e.target.value))}
                disabled={savePlan.isPending}
                className={`mt-1 ${inputClass}`}
              />
            </div>
            <div className="sm:col-span-4">
              <Button type="submit" disabled={savePlan.isPending}>
                {savePlan.isPending ? 'Saving…' : 'Save plan'}
              </Button>
            </div>
            {(formError || savePlan.isError) && (
              <p role="alert" className="text-sm text-red-700 sm:col-span-4">
                {formError ?? errorMessage(savePlan.error)}
              </p>
            )}
          </form>
        )}
      </div>

      <div className={`p-6 ${cardClass}`}>
        <h2 className="text-base font-semibold text-ink">Saved study plans</h2>
        {removePlan.isError && (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {errorMessage(removePlan.error)}
          </p>
        )}
        {startAdaptive.isError && (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {errorMessage(startAdaptive.error)}
          </p>
        )}
        {plans.isPending ? (
          <div className="mt-4">
            <Spinner label="Loading study plans…" />
          </div>
        ) : plans.isError ? (
          <LoadError
            error={plans.error}
            thing="Study plans"
            onRetry={() => plans.refetch()}
            back={{ to: '/', label: 'Back to dashboard' }}
          />
        ) : !plans.data.length ? (
          <p className="mt-3 text-sm text-slate-600">No study plans saved yet.</p>
        ) : (
          <ul className="mt-4 divide-y divide-line">
            {plans.data.map((plan) => {
              const urgencyLabel =
                plan.daysRemaining === 0
                  ? 'Exam today!'
                  : plan.daysRemaining < 0
                    ? 'Past target'
                    : `${plural(plan.daysRemaining, 'day')} left`
              const urgencyClass =
                plan.daysRemaining === 0
                  ? 'border-amber-300 bg-amber-100 text-amber-900'
                  : plan.daysRemaining < 0
                    ? 'border-red-300 bg-red-50 text-red-800'
                    : 'border-indigo-200 bg-indigo-50 text-indigo-800'
              const masteryPct =
                plan.accuracyPct !== null
                  ? Math.max(0, Math.min(100, Math.round(plan.accuracyPct)))
                  : null
              const isStartingThisPlan =
                startAdaptive.isPending && startAdaptive.variables?.lessonId === plan.lessonId

              return (
                <li key={plan.lessonId} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0 flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-semibold text-ink">
                        <Link to={`/lessons/${plan.lessonId}`} className={linkClass}>
                          {plan.lessonTitle}
                        </Link>
                      </p>
                      <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${urgencyClass}`}>
                        {urgencyLabel}
                      </span>
                    </div>
                    <p className="text-xs text-slate-600">
                      Target: {plan.targetDate} · {plural(plan.dueCards, 'due card')} · Recommended today: {plan.recommendedToday}
                    </p>
                    {masteryPct !== null && (
                      <div className="flex max-w-xs items-center gap-2.5">
                        <div
                          className="h-1.5 flex-1 overflow-hidden rounded-full bg-sunken"
                          role="progressbar"
                          aria-label={`${plan.lessonTitle} mastery`}
                          aria-valuenow={masteryPct}
                          aria-valuemin={0}
                          aria-valuemax={100}
                        >
                          <div
                            className="h-full rounded-full bg-brand transition-all"
                            style={{ width: `${masteryPct}%` }}
                          />
                        </div>
                        <span className="text-xs font-medium tabular-nums text-slate-600">
                          {masteryPct}% mastery
                        </span>
                      </div>
                    )}
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center gap-2">
                    <Button
                      variant="primary"
                      className="!min-h-9 !px-3 text-xs"
                      disabled={startAdaptive.isPending}
                      onClick={() =>
                        startAdaptive.mutate({
                          lessonId: plan.lessonId,
                          limit: Math.min(20, Math.max(5, plan.recommendedToday)),
                        })
                      }
                    >
                      {isStartingThisPlan ? 'Starting…' : "Practice today's goal"}
                    </Button>
                    <Button
                      variant="danger"
                      className="!min-h-9 !px-3 text-xs"
                      disabled={removePlan.isPending}
                      onClick={() => removePlan.mutate(plan.lessonId)}
                    >
                      Remove
                    </Button>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>
    </section>
  )
}
