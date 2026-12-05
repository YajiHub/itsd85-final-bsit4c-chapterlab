import { useQuery } from '@tanstack/react-query'
import { api, apiError, type ApiError } from '../api/client'
import type { components } from '../api/schema'

export type Pack = components['schemas']['PackOut']
export type Attempt = components['schemas']['AttemptOut']
export type AttemptItem = components['schemas']['AttemptItemOut']

export const LETTERS = ['A', 'B', 'C', 'D'] as const

export const dateFmt = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

type StatusError = ApiError & { status?: number }

export function isNotFound(error: unknown) {
  return (error as StatusError | null)?.status === 404
}

// Same retry rule as LessonForm: never retry a 404, retry other failures once.
const retry = (count: number, err: unknown) => !isNotFound(err) && count < 1

export function usePack(packId: string) {
  return useQuery({
    queryKey: ['packs', 'detail', packId],
    retry,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/v1/packs/{pack_id}', {
        params: { path: { pack_id: packId } },
      })
      if (error || !data) throw { ...apiError(error), status: response.status } satisfies Partial<StatusError>
      return data
    },
  })
}

export function attemptKey(attemptId: string) {
  return ['attempts', 'detail', attemptId] as const
}

export function useAttempt(attemptId: string) {
  return useQuery({
    queryKey: attemptKey(attemptId),
    retry,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/v1/attempts/{attempt_id}', {
        params: { path: { attempt_id: attemptId } },
      })
      if (error || !data) throw { ...apiError(error), status: response.status } satisfies Partial<StatusError>
      return data
    },
  })
}

export type Section = components['schemas']['Section']
export type SectionKind = components['schemas']['Section']['kind']
export type QuestionKind = NonNullable<components['schemas']['PackQuestion']['kind']>
export type StudyStyle = components['schemas']['LessonInput']['studyStyle']
export type KnowledgeBlueprint = components['schemas']['KnowledgeBlueprint']
export type DomainType = NonNullable<KnowledgeBlueprint['domainType']>
export type MasteryDimension = NonNullable<components['schemas']['PackQuestion']['dimension']>

export const STUDY_STYLES: { value: NonNullable<StudyStyle>; label: string; hint: string }[] = [
  { value: 'auto', label: 'Auto', hint: 'Pick the study tables from what the material contains.' },
  { value: 'theory', label: 'Theory', hint: 'Definitions, distinctions and processes; recall questions.' },
  { value: 'applied', label: 'Applied', hint: 'Commands, procedures and troubleshooting; scenario questions.' },
  { value: 'problem_solving', label: 'Problem solving', hint: 'Formulas and worked solutions; calculation questions.' },
  { value: 'case_based', label: 'Case-based', hint: 'Cases and IRAC blueprints; scenario questions.' },
]

export const KIND_LABEL: Record<QuestionKind, string> = {
  recall: 'Recall',
  distinction: 'Distinction',
  scenario: 'Scenario',
  calculation: 'Calculation',
}

export const SECTION_LABEL: Record<SectionKind, string> = {
  key_terms: 'Key terms',
  distinction: 'Distinction',
  process: 'Process',
  failure_modes: 'Failure modes',
  blueprint: 'Worked blueprint',
  reference_sheet: 'Reference sheet',
  cases: 'Cases',
  must_memorize: 'Must-memorize lists',
  rapid_revision: 'Rapid revision',
  language_guide: 'Language guide',
}

export const DOMAIN_LABEL: Record<DomainType, string> = {
  general: 'General Study',
  legal_case: 'Legal Case · IRAC',
  math_problem: 'Math & Quantitative',
  programming: 'Programming & CS',
  troubleshooting: 'Troubleshooting & Ops',
  historical: 'Historical Analysis',
  scientific_theory: 'Scientific Theory',
  business_case: 'Business Case',
  taxonomy: 'Definitions & Taxonomy',
  foreign_language: 'Foreign Language',
}

export const DIMENSION_LABEL: Record<MasteryDimension, string> = {
  recall: 'Recall',
  enumeration: 'Enumeration',
  understanding: 'Understanding',
  differentiation: 'Differentiation',
  application: 'Application',
  analysis: 'Analysis',
}

export const WORKED_NOTE = 'The reading supports the rule; the answer is worked out from it.'

/** Scenario and calculation answers are worked out; the quote backs the rule, not the result. */
export function isWorked(kind: QuestionKind | null | undefined) {
  return kind === 'scenario' || kind === 'calculation'
}
