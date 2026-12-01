/**
 * Dreamy indie lo-fi ambient background music engine using Web Audio API.
 * 100% procedural (zero external audio files or copyright issues).
 * Warm Rhodes-style electric piano maj7/min9 chords, soft plucked arpeggios,
 * gentle bass, and subtle filtered tape warmth at a relaxed ~72 BPM.
 */

interface ChordStep {
  bass: number
  chord: number[]
  melody: (number | null)[]
}

// Lush Wave-to-Earth-inspired indie jazz-pop progression in C major / A minor
// Frequencies in Hz (warm mid-register voicings)
const PROGRESSION: ChordStep[] = [
  // Fmaj7: F3, A3, C4, E4
  { bass: 87.31, chord: [174.61, 220.0, 261.63, 329.63], melody: [329.63, null, 392.0, 329.63] },
  // Em7: E3, G3, B3, D4
  { bass: 82.41, chord: [164.81, 196.0, 246.94, 293.66], melody: [293.66, null, 329.63, null] },
  // Dm9: D3, F3, A3, C4, E4
  { bass: 73.42, chord: [146.83, 174.61, 220.0, 261.63, 329.63], melody: [329.63, 293.66, 261.63, null] },
  // Cmaj7: C3, G3, B3, E4
  { bass: 65.41, chord: [130.81, 196.0, 246.94, 329.63], melody: [246.94, null, 261.63, null] },
  // Am9: A2, E3, G3, B3, C4
  { bass: 110.0, chord: [164.81, 196.0, 246.94, 261.63], melody: [392.0, null, 329.63, 293.66] },
  // Dm7: D3, F3, A3, C4
  { bass: 73.42, chord: [146.83, 174.61, 220.0, 261.63], melody: [261.63, null, 293.66, null] },
  // G13: G2, F3, A3, B3, E4
  { bass: 98.0, chord: [174.61, 220.0, 246.94, 329.63], melody: [329.63, 293.66, 246.94, null] },
  // Cmaj9: C3, E3, G3, B3, D4
  { bass: 65.41, chord: [130.81, 164.81, 196.0, 246.94, 293.66], melody: [293.66, null, 261.63, null] },
]

const BAR_SECONDS = 3.3 // ~72 BPM, 4 beats per bar

export class AmbientMusicEngine {
  private ctx: AudioContext | null = null
  private master: GainNode | null = null
  private dryBus: GainNode | null = null
  private noiseSource: AudioBufferSourceNode | null = null
  private timer: number | null = null
  private stepIndex = 0
  private volume = 0.45
  private playing = false

  isPlaying(): boolean {
    return this.playing
  }

  setVolume(next: number): void {
    this.volume = Math.max(0, Math.min(1, next))
    if (this.ctx && this.master && this.playing) {
      this.master.gain.setTargetAtTime(this.volume * 0.42, this.ctx.currentTime, 0.08)
    }
  }

  start(): void {
    if (this.playing) return
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
    if (!AudioCtx) return

    const ctx = new AudioCtx()
    this.ctx = ctx

    // Warm master bus with gentle low-pass filter for lo-fi warmth
    const master = ctx.createGain()
    master.gain.setValueAtTime(0.0001, ctx.currentTime)
    master.gain.exponentialRampToValueAtTime(Math.max(0.001, this.volume * 0.42), ctx.currentTime + 1.1)

    const warmthFilter = ctx.createBiquadFilter()
    warmthFilter.type = 'lowpass'
    warmthFilter.frequency.setValueAtTime(2200, ctx.currentTime)
    warmthFilter.Q.setValueAtTime(0.6, ctx.currentTime)

    // Subtle dreamy echo/delay
    const delay = ctx.createDelay(1.0)
    delay.delayTime.setValueAtTime(0.41, ctx.currentTime)
    const feedback = ctx.createGain()
    feedback.gain.setValueAtTime(0.28, ctx.currentTime)
    const wetGain = ctx.createGain()
    wetGain.gain.setValueAtTime(0.26, ctx.currentTime)
    const delayFilter = ctx.createBiquadFilter()
    delayFilter.type = 'lowpass'
    delayFilter.frequency.setValueAtTime(1400, ctx.currentTime)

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
    master.connect(ctx.destination)

    this.master = master
    this.dryBus = dryBus
    this.playing = true

    this.startWarmTexture(ctx, master)
    this.scheduleBar()
    this.timer = window.setInterval(() => this.scheduleBar(), BAR_SECONDS * 1000)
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
    const noise = this.noiseSource
    this.ctx = null
    this.master = null
    this.dryBus = null
    this.noiseSource = null

    if (ctx && master) {
      const now = ctx.currentTime
      master.gain.cancelScheduledValues(now)
      master.gain.setTargetAtTime(0.0001, now, 0.12)
      window.setTimeout(() => {
        try {
          noise?.stop()
        } catch {
          // ignore
        }
        void ctx.close().catch(() => {})
      }, 450)
    }
  }

  private startWarmTexture(ctx: AudioContext, dest: GainNode): void {
    // Ultra-subtle filtered tape/rain texture
    const length = ctx.sampleRate * 3
    const buffer = ctx.createBuffer(1, length, ctx.sampleRate)
    const data = buffer.getChannelData(0)
    let last = 0
    for (let i = 0; i < length; i++) {
      const white = Math.random() * 2 - 1
      last = (last + 0.02 * white) / 1.02
      data[i] = last * 0.6
    }
    const source = ctx.createBufferSource()
    source.buffer = buffer
    source.loop = true

    const bp = ctx.createBiquadFilter()
    bp.type = 'bandpass'
    bp.frequency.setValueAtTime(900, ctx.currentTime)
    bp.Q.setValueAtTime(0.7, ctx.currentTime)

    const gain = ctx.createGain()
    gain.gain.setValueAtTime(0.028, ctx.currentTime)

    source.connect(bp)
    bp.connect(gain)
    gain.connect(dest)
    source.start()
    this.noiseSource = source
  }

  private scheduleBar(): void {
    const ctx = this.ctx
    const bus = this.dryBus
    if (!ctx || !bus || !this.playing) return

    const step = PROGRESSION[this.stepIndex % PROGRESSION.length]
    this.stepIndex += 1
    const start = ctx.currentTime + 0.04

    // Soft muted bass note
    this.playTone(ctx, bus, step.bass, start, BAR_SECONDS * 0.92, 0.16, 'sine', 0.08)

    // Warm Rhodes-like chord strum (slightly staggered per note)
    step.chord.forEach((freq, idx) => {
      const t = start + idx * 0.045
      this.playRhodesNote(ctx, bus, freq, t, BAR_SECONDS * 0.96, 0.085)
    })

    // Gentle dreamy melody plucks across the 4 beats
    const beat = BAR_SECONDS / 4
    step.melody.forEach((freq, idx) => {
      if (!freq) return
      const t = start + idx * beat + 0.03
      this.playTone(ctx, bus, freq * 2, t, beat * 1.4, 0.045, 'triangle', 0.03)
    })
  }

  private playRhodesNote(
    ctx: AudioContext,
    dest: GainNode,
    freq: number,
    start: number,
    duration: number,
    peakGain: number
  ): void {
    const osc1 = ctx.createOscillator()
    const osc2 = ctx.createOscillator()
    osc1.type = 'sine'
    osc2.type = 'triangle'
    osc1.frequency.setValueAtTime(freq, start)
    osc2.frequency.setValueAtTime(freq * 2, start)
    // Gentle chorus detune for indie warmth
    osc1.detune.setValueAtTime((Math.random() - 0.5) * 4, start)
    osc2.detune.setValueAtTime(3.5, start)

    const overtoneGain = ctx.createGain()
    overtoneGain.gain.setValueAtTime(0.18, start)
    overtoneGain.gain.exponentialRampToValueAtTime(0.01, start + 0.45)

    const env = ctx.createGain()
    env.gain.setValueAtTime(0.0001, start)
    env.gain.linearRampToValueAtTime(peakGain, start + 0.05)
    env.gain.exponentialRampToValueAtTime(peakGain * 0.45, start + duration * 0.45)
    env.gain.exponentialRampToValueAtTime(0.0001, start + duration)

    osc1.connect(env)
    osc2.connect(overtoneGain)
    overtoneGain.connect(env)
    env.connect(dest)

    osc1.start(start)
    osc2.start(start)
    osc1.stop(start + duration + 0.05)
    osc2.stop(start + duration + 0.05)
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
    env.gain.exponentialRampToValueAtTime(0.0001, start + duration)

    osc.connect(env)
    env.connect(dest)
    osc.start(start)
    osc.stop(start + duration + 0.05)
  }
}
