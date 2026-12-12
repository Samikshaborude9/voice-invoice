import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '@/lib/api'

// Minimal typings for the (webkit-prefixed) Web Speech API.
interface RecognitionAlternative {
  transcript: string
}
interface RecognitionResult {
  isFinal: boolean
  0: RecognitionAlternative
}
interface RecognitionEvent {
  resultIndex: number
  results: ArrayLike<RecognitionResult>
}
interface RecognitionErrorEvent {
  error: string
}
interface Recognition {
  lang: string
  continuous: boolean
  interimResults: boolean
  maxAlternatives: number
  onresult: ((e: RecognitionEvent) => void) | null
  onerror: ((e: RecognitionErrorEvent) => void) | null
  onend: (() => void) | null
  start(): void
  stop(): void
  abort(): void
}
type RecognitionCtor = new () => Recognition

const getCtor = (): RecognitionCtor | undefined => {
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition
}

export const RECOGNITION_LANG = { auto: 'en-IN', en: 'en-IN', hi: 'hi-IN', mr: 'mr-IN' } as const

export type MicError = 'not-allowed' | 'network' | 'unsupported' | 'audio-capture' | 'other' | null

const canRecord = () =>
  typeof window !== 'undefined' && typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia

export function useSpeechRecognition(onFinal: (text: string) => void) {
  // Web Speech API where available (Chrome/Edge); otherwise record audio and transcribe on the server.
  const supported = typeof window !== 'undefined' && (!!getCtor() || canRecord())
  const recorderRef = useRef<MediaRecorder | null>(null)
  const recRef = useRef<Recognition | null>(null)
  const finalRef = useRef('')
  const errorRef = useRef<MicError>(null)
  const abortedRef = useRef(false)
  const onFinalRef = useRef(onFinal)
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState<MicError>(null)

  useEffect(() => {
    onFinalRef.current = onFinal
  }, [onFinal])

  const start = useCallback((lang: string) => {
    const Ctor = getCtor()
    if (!Ctor) {
      if (!canRecord()) {
        setError('unsupported')
        return
      }
      setError(null)
      setInterim('')
      abortedRef.current = false
      void navigator.mediaDevices
        .getUserMedia({ audio: true })
        .then((stream) => {
          const chunks: Blob[] = []
          const rec = new MediaRecorder(stream)
          recorderRef.current = rec
          rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
          rec.onstop = () => {
            stream.getTracks().forEach((t) => t.stop())
            setListening(false)
            if (abortedRef.current) return
            setInterim('Transcribing…')
            api
              .transcribe(new Blob(chunks, { type: rec.mimeType }))
              .then((text) => onFinalRef.current(text.trim()))
              .catch(() => setError('network'))
              .finally(() => setInterim(''))
          }
          rec.start()
          setListening(true)
          window.setTimeout(() => rec.state === 'recording' && rec.stop(), 15000) // safety cap
        })
        .catch(() => setError('not-allowed'))
      return
    }
    recRef.current?.abort()
    const rec = new Ctor()
    rec.lang = lang
    rec.continuous = false
    rec.interimResults = true
    rec.maxAlternatives = 1
    finalRef.current = ''
    errorRef.current = null
    abortedRef.current = false
    setError(null)
    setInterim('')

    rec.onresult = (e) => {
      let live = ''
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const piece = e.results[i][0].transcript
        if (e.results[i].isFinal) finalRef.current += piece
        else live += piece
      }
      setInterim((finalRef.current + ' ' + live).trim())
    }
    rec.onerror = (e) => {
      if (e.error === 'aborted') return
      if (e.error === 'no-speech') return // handled as an empty result in onend
      errorRef.current =
        e.error === 'not-allowed' || e.error === 'service-not-allowed'
          ? 'not-allowed'
          : e.error === 'network'
            ? 'network'
            : e.error === 'audio-capture'
              ? 'audio-capture'
              : 'other'
      setError(errorRef.current)
    }
    rec.onend = () => {
      setListening(false)
      const text = finalRef.current.trim()
      setInterim('')
      if (abortedRef.current || errorRef.current) return
      onFinalRef.current(text) // '' => nothing heard; the server answers "didn't catch that"
    }
    recRef.current = rec
    try {
      rec.start()
      setListening(true)
    } catch {
      setListening(false)
    }
  }, [])

  const stop = useCallback(() => {
    if (recorderRef.current?.state === 'recording') recorderRef.current.stop()
    else recRef.current?.stop()
  }, [])
  const cancel = useCallback(() => {
    abortedRef.current = true
    if (recorderRef.current?.state === 'recording') recorderRef.current.stop()
    recRef.current?.abort()
    setListening(false)
    setInterim('')
  }, [])

  useEffect(() => () => recRef.current?.abort(), [])

  return { supported, listening, interim, error, start, stop, cancel }
}
