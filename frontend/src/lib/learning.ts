import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { attemptKey } from './study'

export type MasteryOverview = components['schemas']['MasteryOverview']
export type LessonMastery = components['schemas']['LessonMastery']
export type ConceptMasteryOut = components['schemas']['ConceptMasteryOut']
export type DimensionEvidence = components['schemas']['DimensionEvidence']
export type KindMastery = components['schemas']['KindMastery']
export type WeakQuestion = components['schemas']['WeakQuestion']
export type AdaptivePracticeInput = components['schemas']['AdaptivePracticeInput']
export type FlashcardOut = components['schemas']['FlashcardOut']
export type BookmarkInput = components['schemas']['BookmarkInput']
export type BookmarkOut = components['schemas']['BookmarkOut']
export type StudyPlanInput = components['schemas']['StudyPlanInput']
export type StudyPlanOut = components['schemas']['StudyPlanOut']
export type MasterReviewerOut = components['schemas']['MasterReviewerOut']
export type WeakConceptBrief = components['schemas']['WeakConceptBrief']
export type WeakQuestionReview = components['schemas']['WeakQuestionReview']

export const masteryKey = ['learning', 'mastery'] as const
export const masterReviewerKey = (lessonId?: string | null) =>
  ['learning', 'master-reviewer', lessonId ?? null] as const
export const bookmarksKey = ['learning', 'bookmarks'] as const
export const studyPlansKey = ['learning', 'planner'] as const
export const flashcardsKey = (lessonId?: string | null, packId?: string | null) =>
  ['learning', 'flashcards', lessonId ?? null, packId ?? null] as const

export function useMastery(enabled = true) {
  return useQuery({
    queryKey: masteryKey,
    enabled,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/learning/mastery')
      if (error || !data) throw error ?? new Error('Could not load mastery overview.')
      return data
    },
  })
}

export function useMasterReviewer(lessonId?: string | null, enabled = true) {
  const scope = lessonId || null
  return useQuery({
    queryKey: masterReviewerKey(scope),
    enabled,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/learning/master-reviewer', {
        params: { query: { lessonId: scope ?? undefined } },
      })
      if (error || !data) throw error ?? new Error('Could not build your master reviewer.')
      return data
    },
  })
}

export function useStartAdaptivePractice() {
  const navigate = useNavigate()
  const cache = useQueryClient()
  return useMutation({
    mutationFn: async (input?: { lessonId?: string | null; limit?: number }) => {
      const body: AdaptivePracticeInput = {
        lessonId: input?.lessonId ?? null,
        limit: input?.limit ?? 10,
      }
      const { data, error } = await api.POST('/api/v1/learning/adaptive-practice', { body })
      if (error || !data) throw error ?? new Error('Could not start adaptive practice.')
      return data
    },
    onSuccess: (attempt) => {
      cache.setQueryData(attemptKey(attempt.id), attempt)
      void cache.invalidateQueries({ queryKey: ['attempts'] })
      void cache.invalidateQueries({ queryKey: masteryKey })
      navigate(`/practice/${attempt.id}`)
    },
  })
}

export function useFlashcards(filters?: { lessonId?: string | null; packId?: string | null }) {
  const lessonId = filters?.lessonId || null
  const packId = filters?.packId || null
  return useQuery({
    queryKey: flashcardsKey(lessonId, packId),
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/learning/flashcards', {
        params: {
          query: {
            lessonId: lessonId ?? undefined,
            packId: packId ?? undefined,
          },
        },
      })
      if (error || !data) throw error ?? new Error('Could not load flashcards.')
      return data
    },
  })
}

export function useBookmarks() {
  return useQuery({
    queryKey: bookmarksKey,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/learning/bookmarks')
      if (error || !data) throw error ?? new Error('Could not load bookmarks.')
      return data
    },
  })
}

export function useUpsertBookmark() {
  const cache = useQueryClient()
  return useMutation({
    mutationFn: async (body: BookmarkInput) => {
      const { data, error } = await api.POST('/api/v1/learning/bookmarks', { body })
      if (error || !data) throw error ?? new Error('Could not save bookmark.')
      return data
    },
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: bookmarksKey })
    },
  })
}

export function useDeleteBookmark() {
  const cache = useQueryClient()
  return useMutation({
    mutationFn: async (questionId: string) => {
      const { error } = await api.DELETE('/api/v1/learning/bookmarks/{question_id}', {
        params: { path: { question_id: questionId } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: bookmarksKey })
    },
  })
}

export function useStudyPlans() {
  return useQuery({
    queryKey: studyPlansKey,
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/learning/planner')
      if (error || !data) throw error ?? new Error('Could not load study plans.')
      return data
    },
  })
}

export function useUpsertStudyPlan() {
  const cache = useQueryClient()
  return useMutation({
    mutationFn: async ({ lessonId, targetDate, dailyGoal }: { lessonId: string; targetDate: string; dailyGoal: number }) => {
      const body: StudyPlanInput = { targetDate, dailyGoal }
      const { data, error } = await api.PUT('/api/v1/learning/planner/{lesson_id}', {
        params: { path: { lesson_id: lessonId } },
        body,
      })
      if (error || !data) throw error ?? new Error('Could not save study plan.')
      return data
    },
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: studyPlansKey })
    },
  })
}

export function useDeleteStudyPlan() {
  const cache = useQueryClient()
  return useMutation({
    mutationFn: async (lessonId: string) => {
      const { error } = await api.DELETE('/api/v1/learning/planner/{lesson_id}', {
        params: { path: { lesson_id: lessonId } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: studyPlansKey })
    },
  })
}
