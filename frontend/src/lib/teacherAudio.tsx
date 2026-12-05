import { useQuery } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { useAuth } from '../auth'
import { errorMessage } from './errors'
import { markPartListened } from './studyProgress'

export type TeacherLectureStyle = 'conversational' | 'exam_prep' | 'quick_recap'
export type TeacherVoice = components['schemas']['VoiceOut']
export type LectureSegment = components['schemas']['LectureSegment']
export type TeacherAudioStatus =
  | 'idle'
  | 'scripting'
  | 'loading'
  | 'playing'
  | 'paused'
  | 'checkpoint_pause'
  | 'error'
export type TeacherAudioMode = 'read' | 'lecture'

// oxlint-disable-next-line react/only-export-components -- shared rate choices live beside provider
export const TEACHER_RATES = [0.85, 1, 1.15, 1.35] as const

const DEFAULT_VOICE = 'en-US-AndrewMultilingualNeural'
const DEFAULT_RATE = 1
const VOICE_STORAGE_KEY = 'chapterlab:teacher-voice'
const RATE_STORAGE_KEY = 'chapterlab:teacher-rate'
const PAUSES_STORAGE_KEY = 'chapterlab_teacher_pauses_v1'
const DEFAULT_PAUSE_PROMPT = 'Quick recall pause — try answering out loud!'
const MAX_SPEECH_CHARS = 7800

const FALLBACK_VOICES: TeacherVoice[] = [
  {
    id: 'en-US-AndrewMultilingualNeural',
    name: 'Prof. Andrew',
    accent: 'US English',
    style: 'Warm, clear lecturer',
    default: true,
  },
  {
    id: 'en-US-EmmaMultilingualNeural',
    name: 'Prof. Emma',
    accent: 'US English',
    style: 'Friendly, engaging lecturer',
    default: false,
  },
  {
    id: 'en-US-BrianMultilingualNeural',
    name: 'Prof. Brian',
    accent: 'US English',
    style: 'Calm, deep seminar voice',
    default: false,
  },
  {
    id: 'en-US-AvaMultilingualNeural',
    name: 'Prof. Ava',
    accent: 'US English',
    style: 'Expressive, upbeat tutor',
    default: false,
  },
  {
    id: 'en-PH-JamesNeural',
    name: 'Sir James',
    accent: 'Philippine English',
    style: 'Clear male instructor',
    default: false,
  },
  {
    id: 'en-PH-RosaNeural',
    name: "Ma'am Rosa",
    accent: 'Philippine English',
    style: 'Warm female instructor',
    default: false,
  },
]

export type SpeakTextParams = {
  title: string
  text: string
  progressKey?: string
}

export type SpeakSourceParams = {
  title: string
  text?: string
  lessonId?: string
  materialId?: string
  packId?: string
  progressKey?: string
}

export type PlayLectureParams = {
  title?: string
  lessonId?: string
  materialId?: string
  sectionIndex?: number
  packId?: string
  text?: string
  style?: TeacherLectureStyle
  progressKey?: string
}

type PauseAfter = {
  seconds: number
  prompt: string
}

type QueueChunk = {
  text: string
  pauseAfter?: PauseAfter
}

type TeacherAudioValue = {
  status: TeacherAudioStatus
  title: string
  mode: TeacherAudioMode
  lectureStyle: TeacherLectureStyle
  script: string
  voice: string
  voices: TeacherVoice[]
  rate: number
  pausesEnabled: boolean
  pauseRemaining: number
  pausePrompt: string
  currentTime: number
  duration: number
  chunkIndex: number
  chunkCount: number
  error: string | null
  speakText: (params: SpeakTextParams) => Promise<void>
  speakSource: (params: SpeakSourceParams) => Promise<void>
  playLecture: (params: PlayLectureParams) => Promise<void>
  setLectureStyle: (style: TeacherLectureStyle) => void
  setPausesEnabled: (enabled: boolean) => void
  continueFromPause: () => void
  togglePlayPause: () => void
  seek: (seconds: number) => void
  skip: (deltaSeconds: number) => void
  prevChunk: () => void
  nextChunk: () => void
  setVoice: (voiceId: string) => void
  setRate: (rate: number) => void
  close: () => void
}

const TeacherAudioContext = createContext<TeacherAudioValue | null>(null)

function readStoredVoice(): string {
  try {
    const saved = window.localStorage.getItem(VOICE_STORAGE_KEY)
    if (saved && saved.trim()) return saved
  } catch {
    // Ignore storage access errors.
  }
  return DEFAULT_VOICE
}

function readStoredRate(): number {
  try {
    const raw = window.localStorage.getItem(RATE_STORAGE_KEY)
    const parsed = raw ? Number(raw) : NaN
    if (TEACHER_RATES.includes(parsed as (typeof TEACHER_RATES)[number])) return parsed
  } catch {
    // Ignore storage access errors.
  }
  return DEFAULT_RATE
}

function readStoredPausesEnabled(): boolean {
  try {
    const raw = window.localStorage.getItem(PAUSES_STORAGE_KEY)
    if (raw === 'false') return false
    if (raw === 'true') return true
  } catch {
    // Ignore storage access errors.
  }
  return true
}

const CHUNK_TARGET_CHARS = 1150

function splitSpeechChunks(raw: string): string[] {
  const normalized = raw.replace(/\r\n/g, '\n').trim().slice(0, MAX_SPEECH_CHARS)
  if (!normalized) return []
  if (normalized.length <= CHUNK_TARGET_CHARS) return [normalized.replace(/\s+/g, ' ')]

  const chunks: string[] = []
  let current = ''
  const paragraphs = normalized.split(/\n{2,}/)
  for (const rawPara of paragraphs) {
    const para = rawPara.replace(/\s+/g, ' ').trim()
    if (!para) continue
    const sentences = para.split(/(?<=[.!?])\s+/).filter(Boolean)
    for (const sent of sentences) {
      if (sent.length > CHUNK_TARGET_CHARS) {
        if (current) {
          chunks.push(current)
          current = ''
        }
        for (let i = 0; i < sent.length; i += CHUNK_TARGET_CHARS) {
          const piece = sent.slice(i, i + CHUNK_TARGET_CHARS).trim()
          if (piece) chunks.push(piece)
        }
        continue
      }
      const next = current ? `${current} ${sent}` : sent
      if (next.length <= CHUNK_TARGET_CHARS) {
        current = next
      } else {
        if (current) chunks.push(current)
        current = sent
      }
    }
    if (current) {
      chunks.push(current)
      current = ''
    }
  }
  return chunks.length > 0 ? chunks : [prepareSpeechText(normalized)]
}

function prepareSpeechText(raw: string): string {
  const cleaned = raw.replace(/\s+/g, ' ').trim()
  if (cleaned.length <= MAX_SPEECH_CHARS) return cleaned
  const sliced = cleaned.slice(0, MAX_SPEECH_CHARS)
  const lastStop = Math.max(sliced.lastIndexOf('. '), sliced.lastIndexOf('! '), sliced.lastIndexOf('? '))
  if (lastStop > MAX_SPEECH_CHARS * 0.7) return sliced.slice(0, lastStop + 1).trim()
  const lastSpace = sliced.lastIndexOf(' ')
  return (lastSpace > 0 ? sliced.slice(0, lastSpace) : sliced).trim()
}

function buildPackSpeechText(pack: components['schemas']['PackOut']): string {
  const parts: string[] = []
  if (pack.title?.trim()) parts.push(pack.title.trim())
  if (pack.guide?.length) {
    const concepts = pack.guide
      .map((item) => [item.label?.trim(), item.description?.trim()].filter(Boolean).join('. '))
      .filter(Boolean)
      .join(' ')
    if (concepts) parts.push(`Key concepts. ${concepts}`)
  }
  if (pack.sourceParagraphs?.length) {
    const paragraphs = pack.sourceParagraphs
      .map((p) => p.text.replace(/\s+/g, ' ').trim())
      .filter(Boolean)
      .join('\n\n')
    if (paragraphs) parts.push(paragraphs)
  }
  return parts.join('\n\n').slice(0, 8000).trim()
}

function buildQueueChunksFromSegments(
  segments: LectureSegment[] | undefined,
  fallbackText: string,
): QueueChunk[] {
  if (!segments || segments.length === 0) {
    return splitSpeechChunks(fallbackText).map((text) => ({ text }))
  }
  const result: QueueChunk[] = []
  for (const seg of segments) {
    if (seg.kind === 'speech') {
      const pieces = splitSpeechChunks(seg.text ?? '')
      for (const piece of pieces) {
        result.push({ text: piece })
      }
    } else if (seg.kind === 'pause' && result.length > 0) {
      const seconds = typeof seg.seconds === 'number' && seg.seconds >= 2 ? seg.seconds : 5
      const prompt = seg.text?.trim() || DEFAULT_PAUSE_PROMPT
      result[result.length - 1] = {
        ...result[result.length - 1],
        pauseAfter: { seconds, prompt },
      }
    }
  }
  if (result.length === 0) {
    return splitSpeechChunks(fallbackText).map((text) => ({ text }))
  }
  return result
}

export function TeacherAudioProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const objectUrlRef = useRef<string | null>(null)
  const requestIdRef = useRef(0)
  const synthesizedRateRef = useRef(DEFAULT_RATE)
  const lastLectureRef = useRef<PlayLectureParams | null>(null)
  const pauseTimerRef = useRef<number | null>(null)
  const pendingNextRef = useRef<{ nextIdx: number; reqId: number } | null>(null)
  const queueRef = useRef<{
    reqId: number
    chunks: QueueChunk[]
    index: number
    playingIndex: number
    loadingIndex: number | null
    voice: string
    rate: number
    progressKey?: string
    prefetched: Map<number, Promise<Blob>>
    resolvedBlobs: Map<number, Blob>
  } | null>(null)

  const [status, setStatus] = useState<TeacherAudioStatus>('idle')
  const [title, setTitle] = useState('')
  const [mode, setMode] = useState<TeacherAudioMode>('read')
  const [lectureStyle, setLectureStyleState] = useState<TeacherLectureStyle>('conversational')
  const [script, setScript] = useState('')
  const [voice, setVoiceState] = useState<string>(readStoredVoice)
  const [rate, setRateState] = useState<number>(readStoredRate)
  const [pausesEnabled, setPausesEnabledState] = useState<boolean>(readStoredPausesEnabled)
  const pausesEnabledRef = useRef<boolean>(pausesEnabled)
  const [pauseRemaining, setPauseRemaining] = useState(0)
  const [pausePrompt, setPausePrompt] = useState('')
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const [chunkIndex, setChunkIndex] = useState(0)
  const [chunkCount, setChunkCount] = useState(0)
  const [error, setError] = useState<string | null>(null)

  const voicesQuery = useQuery({
    queryKey: ['tts', 'voices'],
    enabled: !!user,
    staleTime: Infinity,
    retry: false,
    queryFn: async () => {
      const { data, error: err } = await api.GET('/api/v1/tts/voices')
      if (err || !data) throw err ?? new Error('Could not load teacher voices.')
      return data.voices
    },
  })

  const voices = useMemo(
    () => (voicesQuery.data && voicesQuery.data.length > 0 ? voicesQuery.data : FALLBACK_VOICES),
    [voicesQuery.data],
  )

  const activeVoice = useMemo(() => {
    if (voices.some((v) => v.id === voice)) return voice
    return voices.find((v) => v.default)?.id ?? voices[0]?.id ?? DEFAULT_VOICE
  }, [voices, voice])

  const revokeObjectUrl = useCallback(() => {
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current)
      objectUrlRef.current = null
    }
  }, [])

  const clearPauseTimer = useCallback(() => {
    if (pauseTimerRef.current !== null) {
      window.clearInterval(pauseTimerRef.current)
      pauseTimerRef.current = null
    }
    pendingNextRef.current = null
    setPauseRemaining(0)
    setPausePrompt('')
  }, [])

  const stopAudioElement = useCallback(() => {
    clearPauseTimer()
    const el = audioRef.current
    if (el) {
      el.pause()
      el.removeAttribute('src')
      el.load()
    }
    revokeObjectUrl()
    setCurrentTime(0)
    setDuration(0)
  }, [clearPauseTimer, revokeObjectUrl])

  useEffect(() => {
    return () => {
      requestIdRef.current += 1
      if (pauseTimerRef.current !== null) {
        window.clearInterval(pauseTimerRef.current)
        pauseTimerRef.current = null
      }
      pendingNextRef.current = null
      revokeObjectUrl()
    }
  }, [revokeObjectUrl])

  // Stop active audio playback if the user signs out.
  useEffect(() => {
    if (!user) {
      requestIdRef.current += 1
      if (pauseTimerRef.current !== null) {
        window.clearInterval(pauseTimerRef.current)
        pauseTimerRef.current = null
      }
      pendingNextRef.current = null
      const el = audioRef.current
      if (el) {
        el.pause()
        el.removeAttribute('src')
        el.load()
      }
      revokeObjectUrl()
      lastLectureRef.current = null
    }
  }, [user, revokeObjectUrl])

  const fetchChunkBlob = useCallback(
    async (chunkText: string, targetVoice: string, targetRate: number): Promise<Blob> => {
      const { data, error: apiErr } = await api.POST('/api/v1/tts/speak', {
        body: { text: chunkText, voice: targetVoice, rate: targetRate },
        parseAs: 'blob',
      })
      if (apiErr || !(data instanceof Blob)) {
        throw new Error(errorMessage(apiErr, 'Could not generate teacher voice audio.'))
      }
      return data
    },
    [],
  )

  const prefetchChunk = useCallback(
    (q: NonNullable<typeof queueRef.current>, idx: number) => {
      if (idx < 0 || idx >= q.chunks.length) return
      if (q.resolvedBlobs.has(idx) || q.prefetched.has(idx)) return
      const p = fetchChunkBlob(q.chunks[idx].text, q.voice, q.rate).then(
        (blob) => {
          q.resolvedBlobs.set(idx, blob)
          return blob
        },
        (err) => {
          q.prefetched.delete(idx)
          throw err
        },
      )
      q.prefetched.set(idx, p)
      // Prevent unhandled rejection when prefetching in the background.
      void p.catch(() => {})
    },
    [fetchChunkBlob],
  )

  const playQueueChunk = useCallback(
    async (idx: number, reqId: number) => {
      const q = queueRef.current
      if (!q || q.reqId !== reqId || idx < 0 || idx >= q.chunks.length) return
      if (q.loadingIndex === idx) return

      clearPauseTimer()
      q.index = idx
      q.loadingIndex = idx
      setChunkIndex(idx + 1)
      setChunkCount(q.chunks.length)
      setError(null)

      const cachedBlob = q.resolvedBlobs.get(idx)
      if (!cachedBlob) {
        setStatus('loading')
      }

      try {
        let blob: Blob
        if (cachedBlob) {
          blob = cachedBlob
        } else {
          let promise = q.prefetched.get(idx)
          if (!promise) {
            prefetchChunk(q, idx)
            promise = q.prefetched.get(idx)!
          }
          try {
            blob = await promise
          } catch {
            // If an earlier background prefetch failed, retry once cleanly on demand.
            if (requestIdRef.current !== reqId || q.index !== idx) return
            q.prefetched.delete(idx)
            blob = await fetchChunkBlob(q.chunks[idx].text, q.voice, q.rate)
            q.resolvedBlobs.set(idx, blob)
          }
        }

        if (requestIdRef.current !== reqId || q.index !== idx) return

        q.playingIndex = idx
        q.loadingIndex = null

        // Prefetch only the immediately following chunk while this one plays.
        prefetchChunk(q, idx + 1)

        const nextUrl = URL.createObjectURL(blob)
        const el = audioRef.current
        if (!el) {
          URL.revokeObjectURL(nextUrl)
          setStatus('error')
          setError('Audio player is unavailable.')
          return
        }

        el.pause()
        revokeObjectUrl()
        objectUrlRef.current = nextUrl
        synthesizedRateRef.current = q.rate
        el.src = nextUrl
        el.playbackRate = 1
        setCurrentTime(0)
        setDuration(0)

        try {
          await el.play()
          if (requestIdRef.current !== reqId || q.index !== idx) return
          setStatus('playing')
        } catch {
          if (requestIdRef.current !== reqId || q.index !== idx) return
          setStatus('paused')
        }
      } catch (err) {
        if (requestIdRef.current !== reqId || q.index !== idx) return
        q.loadingIndex = null
        setStatus('error')
        setError(errorMessage(err, 'Could not generate teacher voice audio.'))
      }
    },
    [clearPauseTimer, fetchChunkBlob, prefetchChunk, revokeObjectUrl],
  )

  const startCheckpointPause = useCallback(
    (pause: PauseAfter, nextIdx: number, reqId: number) => {
      clearPauseTimer()
      let remaining = Math.max(1, Math.round(pause.seconds))
      pendingNextRef.current = { nextIdx, reqId }
      setPauseRemaining(remaining)
      setPausePrompt(pause.prompt || DEFAULT_PAUSE_PROMPT)
      setStatus('checkpoint_pause')

      pauseTimerRef.current = window.setInterval(() => {
        if (requestIdRef.current !== reqId) {
          clearPauseTimer()
          return
        }
        remaining -= 1
        if (remaining <= 0) {
          clearPauseTimer()
          void playQueueChunk(nextIdx, reqId)
        } else {
          setPauseRemaining(remaining)
        }
      }, 1000)
    },
    [clearPauseTimer, playQueueChunk],
  )

  const continueFromPause = useCallback(() => {
    const pending = pendingNextRef.current
    clearPauseTimer()
    if (pending && requestIdRef.current === pending.reqId) {
      void playQueueChunk(pending.nextIdx, pending.reqId)
    }
  }, [clearPauseTimer, playQueueChunk])

  const synthesizeQueueAndPlay = useCallback(
    async (
      chunks: QueueChunk[],
      targetVoice: string,
      targetRate: number,
      reqId: number,
      progressKey?: string,
    ) => {
      if (chunks.length === 0) {
        if (requestIdRef.current !== reqId) return
        setStatus('error')
        setError('There is no text to read aloud.')
        return
      }
      queueRef.current = {
        reqId,
        chunks,
        index: 0,
        playingIndex: -1,
        loadingIndex: null,
        voice: targetVoice,
        rate: targetRate,
        progressKey,
        prefetched: new Map(),
        resolvedBlobs: new Map(),
      }
      setChunkIndex(1)
      setChunkCount(chunks.length)
      await playQueueChunk(0, reqId)
    },
    [playQueueChunk],
  )

  const synthesizeAndPlay = useCallback(
    async (
      text: string,
      targetVoice: string,
      targetRate: number,
      reqId: number,
      progressKey?: string,
      segments?: LectureSegment[],
    ) => {
      const chunks = buildQueueChunksFromSegments(segments, text)
      await synthesizeQueueAndPlay(chunks, targetVoice, targetRate, reqId, progressKey)
    },
    [synthesizeQueueAndPlay],
  )

  const speakText = useCallback(
    async ({ title: nextTitle, text, progressKey }: SpeakTextParams) => {
      const reqId = ++requestIdRef.current
      stopAudioElement()
      lastLectureRef.current = null
      const trimmed = text.trim()
      setMode('read')
      setTitle(nextTitle.trim() || 'Read aloud')
      setScript(trimmed)
      setError(null)
      await synthesizeAndPlay(trimmed, activeVoice, rate, reqId, progressKey)
    },
    [activeVoice, rate, stopAudioElement, synthesizeAndPlay],
  )

  const speakSource = useCallback(
    async (params: SpeakSourceParams) => {
      if (params.text?.trim()) {
        await speakText({ title: params.title, text: params.text, progressKey: params.progressKey })
        return
      }

      const reqId = ++requestIdRef.current
      stopAudioElement()
      lastLectureRef.current = null
      setMode('read')
      setTitle(params.title.trim() || 'Read aloud')
      setScript('')
      setError(null)
      setStatus('loading')

      try {
        let spokenText = ''
        if (params.packId) {
          const { data, error: apiErr } = await api.GET('/api/v1/packs/{pack_id}', {
            params: { path: { pack_id: params.packId } },
          })
          if (requestIdRef.current !== reqId) return
          if (apiErr || !data) {
            setStatus('error')
            setError(errorMessage(apiErr, 'Could not load study pack text to read aloud.'))
            return
          }
          spokenText = buildPackSpeechText(data)
        } else if (params.lessonId && params.materialId) {
          const { data, error: apiErr } = await api.GET('/api/v1/lessons/{lesson_id}/materials/{material_id}', {
            params: { path: { lesson_id: params.lessonId, material_id: params.materialId } },
          })
          if (requestIdRef.current !== reqId) return
          if (apiErr || !data) {
            setStatus('error')
            setError(errorMessage(apiErr, 'Could not load material text to read aloud.'))
            return
          }
          spokenText = data.sections
            .map((section) => section.text.replace(/\s+/g, ' ').trim())
            .filter(Boolean)
            .join('\n\n')
            .slice(0, 8000)
            .trim()
        }

        if (!spokenText) {
          setStatus('error')
          setError('There is no text to read aloud.')
          return
        }

        setScript(spokenText)
        await synthesizeAndPlay(spokenText, activeVoice, rate, reqId, params.progressKey)
      } catch (err) {
        if (requestIdRef.current !== reqId) return
        setStatus('error')
        setError(errorMessage(err, 'Could not load text to read aloud.'))
      }
    },
    [activeVoice, rate, speakText, stopAudioElement, synthesizeAndPlay],
  )

  const playLecture = useCallback(
    async (params: PlayLectureParams) => {
      const reqId = ++requestIdRef.current
      const chosenStyle = params.style ?? lectureStyle
      stopAudioElement()
      lastLectureRef.current = { ...params, style: chosenStyle }
      setMode('lecture')
      setLectureStyleState(chosenStyle)
      setTitle(params.title?.trim() || 'Teacher lecture')
      setScript('')
      setError(null)
      setStatus('scripting')

      try {
        const { data, error: apiErr } = await api.POST('/api/v1/tts/lecture', {
          body: {
            title: params.title ?? null,
            lessonId: params.lessonId ?? null,
            materialId: params.materialId ?? null,
            sectionIndex: params.sectionIndex ?? null,
            packId: params.packId ?? null,
            text: params.text ?? null,
            style: chosenStyle,
          },
        })
        if (requestIdRef.current !== reqId) return
        if (apiErr || !data) {
          setStatus('error')
          setError(errorMessage(apiErr, 'Could not write a teacher lecture for this material.'))
          return
        }

        setTitle(data.title || params.title || 'Teacher lecture')
        setScript(data.script)
        setLectureStyleState(data.style)
        await synthesizeAndPlay(
          data.script,
          activeVoice,
          rate,
          reqId,
          params.progressKey,
          data.segments,
        )
      } catch (err) {
        if (requestIdRef.current !== reqId) return
        setStatus('error')
        setError(errorMessage(err, 'Could not write a teacher lecture for this material.'))
      }
    },
    [activeVoice, lectureStyle, rate, stopAudioElement, synthesizeAndPlay],
  )

  const setLectureStyle = useCallback(
    (nextStyle: TeacherLectureStyle) => {
      setLectureStyleState(nextStyle)
      if (mode === 'lecture' && lastLectureRef.current) {
        void playLecture({ ...lastLectureRef.current, style: nextStyle })
      }
    },
    [mode, playLecture],
  )

  const setPausesEnabled = useCallback(
    (enabled: boolean) => {
      pausesEnabledRef.current = enabled
      setPausesEnabledState(enabled)
      try {
        window.localStorage.setItem(PAUSES_STORAGE_KEY, String(enabled))
      } catch {
        // Ignore storage errors.
      }
      if (!enabled && pendingNextRef.current) {
        continueFromPause()
      }
    },
    [continueFromPause],
  )

  const togglePlayPause = useCallback(() => {
    if (pendingNextRef.current) {
      continueFromPause()
      return
    }
    const el = audioRef.current
    if (!el || !el.src) return
    if (el.paused) {
      void el.play().then(
        () => setStatus('playing'),
        () => setStatus('paused'),
      )
    } else {
      el.pause()
      setStatus('paused')
    }
  }, [continueFromPause])

  const seek = useCallback((seconds: number) => {
    const el = audioRef.current
    if (!el || !Number.isFinite(el.duration)) return
    const clamped = Math.max(0, Math.min(el.duration, seconds))
    el.currentTime = clamped
    setCurrentTime(clamped)
  }, [])

  const skip = useCallback((deltaSeconds: number) => {
    const el = audioRef.current
    if (!el) return
    const max = Number.isFinite(el.duration) ? el.duration : el.currentTime + Math.max(0, deltaSeconds)
    const clamped = Math.max(0, Math.min(max, el.currentTime + deltaSeconds))
    el.currentTime = clamped
    setCurrentTime(clamped)
  }, [])

  const setVoice = useCallback(
    (voiceId: string) => {
      setVoiceState(voiceId)
      try {
        window.localStorage.setItem(VOICE_STORAGE_KEY, voiceId)
      } catch {
        // Ignore storage errors.
      }
      if (status !== 'idle' && script.trim()) {
        const reqId = ++requestIdRef.current
        const existingChunks = queueRef.current?.chunks
        const existingProgressKey = queueRef.current?.progressKey
        if (existingChunks && existingChunks.length > 0) {
          void synthesizeQueueAndPlay(existingChunks, voiceId, rate, reqId, existingProgressKey)
        } else {
          void synthesizeAndPlay(script, voiceId, rate, reqId, existingProgressKey)
        }
      }
    },
    [rate, script, status, synthesizeAndPlay, synthesizeQueueAndPlay],
  )

  const setRate = useCallback((nextRate: number) => {
    setRateState(nextRate)
    try {
      window.localStorage.setItem(RATE_STORAGE_KEY, String(nextRate))
    } catch {
      // Ignore storage errors.
    }
    const el = audioRef.current
    if (el && el.src) {
      const relative = nextRate / (synthesizedRateRef.current || 1)
      el.playbackRate = Math.max(0.5, Math.min(2, relative))
    }
  }, [])

  const close = useCallback(() => {
    requestIdRef.current += 1
    queueRef.current = null
    stopAudioElement()
    lastLectureRef.current = null
    setStatus('idle')
    setTitle('')
    setScript('')
    setChunkIndex(0)
    setChunkCount(0)
    setError(null)
  }, [stopAudioElement])

  const prevChunk = useCallback(() => {
    const q = queueRef.current
    if (!q || q.reqId !== requestIdRef.current || q.index <= 0) return
    void playQueueChunk(q.index - 1, q.reqId)
  }, [playQueueChunk])

  const nextChunk = useCallback(() => {
    const q = queueRef.current
    if (!q || q.reqId !== requestIdRef.current || q.index + 1 >= q.chunks.length) return
    void playQueueChunk(q.index + 1, q.reqId)
  }, [playQueueChunk])

  const effectiveStatus: TeacherAudioStatus = user ? status : 'idle'

  const value = useMemo<TeacherAudioValue>(
    () => ({
      status: effectiveStatus,
      title: user ? title : '',
      mode,
      lectureStyle,
      script: user ? script : '',
      voice: activeVoice,
      voices,
      rate,
      pausesEnabled,
      pauseRemaining: user ? pauseRemaining : 0,
      pausePrompt: user ? pausePrompt : '',
      currentTime: user ? currentTime : 0,
      duration: user ? duration : 0,
      chunkIndex: user ? chunkIndex : 0,
      chunkCount: user ? chunkCount : 0,
      error: user ? error : null,
      speakText,
      speakSource,
      playLecture,
      setLectureStyle,
      setPausesEnabled,
      continueFromPause,
      togglePlayPause,
      seek,
      skip,
      prevChunk,
      nextChunk,
      setVoice,
      setRate,
      close,
    }),
    [
      user,
      effectiveStatus,
      title,
      mode,
      lectureStyle,
      script,
      activeVoice,
      voices,
      rate,
      pausesEnabled,
      pauseRemaining,
      pausePrompt,
      currentTime,
      duration,
      chunkIndex,
      chunkCount,
      error,
      speakText,
      speakSource,
      playLecture,
      setLectureStyle,
      setPausesEnabled,
      continueFromPause,
      togglePlayPause,
      seek,
      skip,
      prevChunk,
      nextChunk,
      setVoice,
      setRate,
      close,
    ],
  )

  return (
    <TeacherAudioContext.Provider value={value}>
      {children}
      <audio
        ref={audioRef}
        preload="auto"
        onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => {
          const d = e.currentTarget.duration
          setDuration(Number.isFinite(d) ? d : 0)
        }}
        onDurationChange={(e) => {
          const d = e.currentTarget.duration
          setDuration(Number.isFinite(d) ? d : 0)
        }}
        onPlay={() => setStatus('playing')}
        onPause={() => {
          setStatus((prev) => (prev === 'playing' ? 'paused' : prev))
        }}
        onEnded={() => {
          const q = queueRef.current
          if (q && q.reqId === requestIdRef.current && q.loadingIndex === null) {
            const nextIdx = q.playingIndex + 1
            if (nextIdx < q.chunks.length) {
              const currentChunk = q.chunks[q.playingIndex]
              if (pausesEnabledRef.current && currentChunk?.pauseAfter) {
                prefetchChunk(q, nextIdx)
                startCheckpointPause(currentChunk.pauseAfter, nextIdx, q.reqId)
                return
              }
              void playQueueChunk(nextIdx, q.reqId)
              return
            }
            if (q.progressKey) {
              markPartListened(q.progressKey)
            }
          }
          setStatus('paused')
          if (audioRef.current && Number.isFinite(audioRef.current.duration)) {
            setCurrentTime(audioRef.current.duration)
          }
        }}
      />
    </TeacherAudioContext.Provider>
  )
}

// oxlint-disable-next-line react/only-export-components -- hook lives beside its provider
export function useTeacherAudio() {
  const ctx = useContext(TeacherAudioContext)
  if (!ctx) throw new Error('useTeacherAudio must be used inside <TeacherAudioProvider>')
  return ctx
}
