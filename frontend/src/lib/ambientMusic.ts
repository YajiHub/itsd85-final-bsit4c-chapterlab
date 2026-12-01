/**
 * Dreamy indie lo-fi ambient background music engine using Web Audio API.
 * 100% procedural (zero external audio files or copyright issues).
 * Tuned for clean, glitch-free playback on both desktop and mobile speakers
 * (playback latencyHint, compressor limiter, smooth envelopes, no noise static).
 */

interface ChordStep {
  bass: number
  chord: number[]
  melody: (number | null)[]
}

// Lush Wave-to-Earth-inspired indie jazz-pop progression in C major / A minor
const PROGRESSION: ChordStep[] = [
  // Fmaj7: F3, A3, C4, E4
  { bass: 87.31, chord: [174.61, 220.0, 261.63, 329.63], melody: [329.63, null, 392.0, 329.63] },
  // Em7: E3, G3, B3, D4
  { bass: 82.41, chord: [164.81, 196.0, 246.94, 293.66], melody: [293.66, null, 329.63, null] },
  // Dm7: D3, F3, A3, C4
  { bass: 73.42, chord: [146.83, 174.61, 220.0, 261.63], melody: [329.63, 293.66, 261.63, null] },
  // Cmaj7: C3, G3, B3, E4
  { bass: 65.41, chord: [130.81, 196.0, 246.94, 329.63], melody: [246.94, null, 261.63, null] },
  // Am7: A2, E3, G3, C4
  { bass: 110.0, chord: [164.81, 196.0, 246.94, 261.63], melody: [392.0, null, 329.63, 293.66] },
  // Dm7: D3, F3, A3, C4
  { bass: 73.42, chord: [146.83, 174.61, 220.0, 261.63], melody: [261.63, null, 293.66, null] },
  // G13: G2, F3, A3, E4
  { bass: 98.0, chord: [174.61, 220.0, 246.94, 329.63], melody: [329.63, 293.66, 246.94, null] },
  // Cmaj7: C3, E3, G3, B3
  { bass: 65.41, chord: [130.81, 164.81, 196.0, 246.94], melody: [293.66, null, 261.63, null] },
]

const BAR_SECONDS = 3.4 // ~70 BPM, 4 beats per bar

export class AmbientMusicEngine {
  private ctx: AudioContext | null = null
  private master: GainNode | null = null
  private dryBus: GainNode | null = null
  private timer: number | null = null
  private nextBarTime = 0
  private stepIndex = 0
  private volume = 0.45
  private playing = false

  isPlaying(): boolean {
    return this.playing
  }

  setVolume(next: number): void {
    this.volume = Math.max(0, Math.min(1, next))
    if (this.ctx && this.master && this.playing) {
      this.master.gain.setTargetAtTime(this.volume * 0.38, this.ctx.currentTime, 0.1)
    }
  }

  start(): void {
    if (this.playing) return
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
    if (!AudioCtx) return

    // 'playback' requests a larger, glitch-free hardware audio buffer on mobile devices.
    const ctx = new AudioCtx({ latencyHint: 'playback' })
    this.ctx = ctx
    if (ctx.state === 'suspended') {
      void ctx.resume().catch(() => {})
    }

    const master = ctx.createGain()
    master.gain.setValueAtTime(0.0001, ctx.currentTime)
    master.gain.linearRampToValueAtTime(Math.max(0.001, this.volume * 0.38), ctx.currentTime + 1.2)

    // Soft limiter prevents any clipping or crackle on phone speakers
    const limiter = ctx.createDynamicsCompressor()
    limiter.threshold.setValueAtTime(-14, ctx.currentTime)
    limiter.knee.setValueAtTime(18, ctx.currentTime)
    limiter.ratio.setValueAtTime(4, ctx.currentTime)
    limiter.attack.setValueAtTime(0.01, ctx.currentTime)
    limiter.release.setValueAtTime(0.25, ctx.currentTime)

    // Warm low-pass filter for mellow Rhodes warmth
    const warmthFilter = ctx.createBiquadFilter()
    warmthFilter.type = 'lowpass'
    warmthFilter.frequency.setValueAtTime(1900, ctx.currentTime)
    warmthFilter.Q.setValueAtTime(0.5, ctx.currentTime)

    // Gentle dreamy echo/delay
    const delay = ctx.createDelay(1.0)
    delay.delayTime.setValueAtTime(0.42, ctx.currentTime)
    const feedback = ctx.createGain()
    feedback.gain.setValueAtTime(0.22, ctx.currentTime)
    const wetGain = ctx.createGain()
    wetGain.gain.setValueAtTime(0.2, ctx.currentTime)
    const delayFilter = ctx.createBiquadFilter()
    delayFilter.type = 'lowpass'
    delayFilter.frequency.setValueAtTime(1200, ctx.currentTime)

    const dryBus = ctx.createGain()
    dryBus.gain.setValueAtTime(1.0, ctx.currentTime)

    dryBus.connect(warmthFilter)
    dryBus.connect(delay)
    delay.connect(delayFilter)
    delayFilter.connect(feedback)
    feedback.connect(delay)
    delayFilter.connect(wetGain)
    wetGain.connect(warmthFilter)

    warmthFilter.connect(master)
    master.connect(limiter)
    limiter.connect(ctx.destination)

    this.master = master
    this.dryBus = dryBus
    this.playing = true
    this.nextBarTime = ctx.currentTime + 0.15

    this.pumpSchedule()
    // Lookahead scheduler runs every 500ms and schedules bars accurately on the audio clock
    this.timer = window.setInterval(() => this.pumpSchedule(), 500)
  }

  stop(): void {
    if (!this.playing) return
    this.playing = false
    if (this.timer !== null) {
      window.clearInterval(this.timer)
      this.timer = null
    }
    const ctx = this.ctx
    const master = this.master
    this.ctx = null
    this.master = null
    this.dryBus = null

    if (ctx && master) {
      const now = ctx.currentTime
      master.gain.cancelScheduledValues(now)
      master.gain.setTargetAtTime(0.0001, now, 0.12)
      window.setTimeout(() => {
        void ctx.close().catch(() => {})
      }, 450)
    }
  }

  private pumpSchedule(): void {
    const ctx = this.ctx
    if (!ctx || !this.playing) return
    if (ctx.state === 'suspended') {
      void ctx.resume().catch(() => {})
    }
    // Keep at least 1.5s scheduled ahead on the hardware audio clock so mobile JS throttling never stutters
    const horizon = ctx.currentTime + 1.5
    if (this.nextBarTime < ctx.currentTime + 0.05) {
      this.nextBarTime = ctx.currentTime + 0.12
    }
    while (this.nextBarTime < horizon) {
      this.scheduleBar(this.nextBarTime)
      this.nextBarTime += BAR_SECONDS
    }
  }

  private scheduleBar(start: number): void {
    const ctx = this.ctx
    const bus = this.dryBus
    if (!ctx || !bus || !this.playing) return

    const step = PROGRESSION[this.stepIndex % PROGRESSION.length]
    this.stepIndex += 1

    // Soft warm bass
    this.playTone(ctx, bus, step.bass, start, BAR_SECONDS * 0.94, 0.14, 'sine', 0.12)

    // Smooth Rhodes-style chord strum
    step.chord.forEach((freq, idx) => {
      const t = start + idx * 0.05
      this.playTone(ctx, bus, freq, t, BAR_SECONDS * 0.94, 0.068, 'sine', 0.09)
    })

    // Gentle dreamy melody notes across the 4 beats
    const beat = BAR_SECONDS / 4
    step.melody.forEach((freq, idx) => {
      if (!freq) return
      const t = start + idx * beat + 0.04
      this.playTone(ctx, bus, freq * 2, t, beat * 1.45, 0.036, 'triangle', 0.045)
    })
  }

  private playTone(
    ctx: AudioContext,
    dest: GainNode,
    freq: number,
    start: number,
    duration: number,
    peakGain: number,
    type: OscillatorType,
    attack: number
  ): void {
    const osc = ctx.createOscillator()
    osc.type = type
    osc.frequency.setValueAtTime(freq, start)

    const env = ctx.createGain()
    env.gain.setValueAtTime(0.0001, start)
    env.gain.linearRampToValueAtTime(peakGain, start + attack)
    env.gain.exponentialRampToValueAtTime(peakGain * 0.4, start + duration * 0.5)
    env.gain.exponentialRampToValueAtTime(0.0001, start + duration)

    osc.connect(env)
    env.connect(dest)
    osc.start(start)
    osc.stop(start + duration + 0.06)
  }
}
