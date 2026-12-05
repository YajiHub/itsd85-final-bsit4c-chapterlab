import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { attemptKey } from './study'

export type ReviewSummary = components['schemas']['ReviewSummary']
export type ExamSource = components['schemas']['ExamSource']
export type ExamInput = components['schemas']['ExamInput']
export type SingleQuestionFormat = NonNullable<ExamInput['questionFormats']>[number]

export const QUESTION_FORMAT_OPTIONS: ReadonlyArray<{ value: SingleQuestionFormat; label: string }> = [
  { value: 'multiple_choice', label: 'Multiple choice' },
  { value: 'true_false', label: 'True or false' },
  { value: 'identification', label: 'Identification' },
  { value: 'fill_in_the_blank', label: 'Fill in the blank' },
  { value: 'matching', label: 'Matching' },
  { value: 'sequencing', label: 'Sequencing' },
  { value: 'enumeration', label: 'Enumeration' },
  { value: 'short_explanation', label: 'Short explanation' },
  { value: 'worked_problem', label: 'Worked problem' },
  { value: 'case_analysis', label: 'Case analysis' },
]

export const reviewKey = ['review'] as const

/** Due counts for spaced review, grouped by the student's own calendar days. */
export function useReviewSummary() {
  return useQuery({
    queryKey: reviewKey,
    // Re-check now and then so questions that become due show up without a reload.
    refetchInterval: 5 * 60_000,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/review', {
        params: { query: { tz_offset: -new Date().getTimezoneOffset() } },
      })
      if (error || !data) throw error ?? new Error('Could not load your review schedule.')
      return data
    },
  })
}

export function useExamSources(fresh = false) {
  return useQuery({
    queryKey: ['exams', 'sources', fresh],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/exams/sources', { params: { query: { fresh } } })
      if (error || !data) throw error ?? new Error('Could not load your lessons.')
      return data
    },
  })
}

/** Start a session and open it; the attempt is seeded into the cache so it opens instantly. */
function useStartSession<T>(start: (input: T) => Promise<components['schemas']['AttemptOut']>) {
  const navigate = useNavigate()
  const cache = useQueryClient()
  return useMutation({
    mutationFn: start,
    onSuccess: (attempt) => {
      cache.setQueryData(attemptKey(attempt.id), attempt)
      void cache.invalidateQueries({ queryKey: ['attempts'] })
      navigate(`/practice/${attempt.id}`)
    },
  })
}

export function useStartReview() {
  return useStartSession(async (packId?: string) => {
    const { data, error } = await api.POST('/api/v1/review/start', { body: { packId: packId ?? null, limit: 20 } })
    if (error || !data) throw error ?? new Error('Could not start the review.')
    return data
  })
}

export function useStartExam() {
  return useStartSession(async (body: ExamInput) => {
    const { data, error } = await api.POST('/api/v1/exams', { body })
    if (error || !data) throw error ?? new Error('Could not start the exam.')
    return data
  })
}
