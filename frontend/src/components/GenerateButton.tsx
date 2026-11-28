import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import { errorMessage } from '../lib/errors'
import { Button } from './Button'

/** Generate a study pack from a lesson; on success open it. Pending and error states render in place. */
export function GenerateButton({ lessonId, lessonTitle }: { lessonId: string; lessonTitle: string }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const generate = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/lessons/{lesson_id}/generate', {
        params: { path: { lesson_id: lessonId } },
      })
      if (error || !data) throw error ?? new Error('Could not generate a study pack.')
      return data
    },
    onSuccess: async ({ packId }) => {
      await queryClient.invalidateQueries({ queryKey: ['packs'] })
      navigate(`/packs/${packId}`)
    },
  })

  return (
    <div className="flex flex-col items-start gap-1">
      <Button
        variant="secondary"
        onClick={() => generate.mutate()}
        disabled={generate.isPending}
        aria-label={`Generate study pack from ${lessonTitle}`}
      >
        {generate.isPending ? 'Generating…' : 'Generate study pack'}
      </Button>
      <div aria-live="polite" className="text-sm">
        {generate.isPending && <p className="text-slate-600">Generating… this can take up to a minute.</p>}
        {generate.isError && (
          <p className="max-w-xs text-red-700">{errorMessage(generate.error, 'Could not generate a study pack.')}</p>
        )}
      </div>
    </div>
  )
}
