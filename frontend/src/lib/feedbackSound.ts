let audioContext: AudioContext | null = null
let lastPlayedAt = 0

const SOUND_COOLDOWN_MS = 100

function createAudioContext(): AudioContext | null {
  if (!('AudioContext' in window)) {
    return null
  }

  if (!audioContext || audioContext.state === 'closed') {
    audioContext = new AudioContext()
  }

  return audioContext
}

function playShot(context: AudioContext): void {
  if (context.state !== 'running') {
    return
  }

  const startAt = context.currentTime
  const duration = 0.2
  const sampleCount = Math.floor(context.sampleRate * duration)
  const noiseBuffer = context.createBuffer(1, sampleCount, context.sampleRate)
  const noiseData = noiseBuffer.getChannelData(0)

  for (let index = 0; index < sampleCount; index += 1) {
    const decay = Math.exp((-9 * index) / sampleCount)
    noiseData[index] = (Math.random() * 2 - 1) * decay
  }

  const masterGain = context.createGain()
  masterGain.gain.setValueAtTime(0.16, startAt)
  masterGain.connect(context.destination)

  const noiseSource = context.createBufferSource()
  noiseSource.buffer = noiseBuffer

  const noiseFilter = context.createBiquadFilter()
  noiseFilter.type = 'lowpass'
  noiseFilter.frequency.setValueAtTime(1800, startAt)
  noiseFilter.frequency.exponentialRampToValueAtTime(350, startAt + duration)

  const noiseGain = context.createGain()
  noiseGain.gain.setValueAtTime(0.9, startAt)
  noiseGain.gain.exponentialRampToValueAtTime(0.001, startAt + duration)

  noiseSource.connect(noiseFilter)
  noiseFilter.connect(noiseGain)
  noiseGain.connect(masterGain)
  noiseSource.start(startAt)
  noiseSource.stop(startAt + duration)

  const thump = context.createOscillator()
  thump.type = 'sine'
  thump.frequency.setValueAtTime(105, startAt)
  thump.frequency.exponentialRampToValueAtTime(42, startAt + 0.12)

  const thumpGain = context.createGain()
  thumpGain.gain.setValueAtTime(0.8, startAt)
  thumpGain.gain.exponentialRampToValueAtTime(0.001, startAt + 0.14)

  thump.connect(thumpGain)
  thumpGain.connect(masterGain)
  thump.start(startAt)
  thump.stop(startAt + 0.14)
}

export function playGunshotSound(): void {
  const now = Date.now()
  if (now - lastPlayedAt < SOUND_COOLDOWN_MS) {
    return
  }
  lastPlayedAt = now

  const context = createAudioContext()
  if (!context) {
    return
  }

  if (context.state === 'suspended') {
    void context.resume().then(
      () => playShot(context),
      (error: unknown) => {
        console.error('Unable to resume audio for feedback sound.', error)
      },
    )
    return
  }

  playShot(context)
}
