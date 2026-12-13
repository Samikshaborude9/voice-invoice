import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError } from '@/lib/api'

const TTS_LANG = { en: 'en-IN', hi: 'hi-IN', mr: 'mr-IN' } as const

function pickVoice(lang: string): SpeechSynthesisVoice | undefined {
  const voices = window.speechSynthesis.getVoices()
  const prefix = lang.split('-')[0]
  return (
    voices.find((v) => v.lang.replace('_', '-') === lang) ??
    voices.find((v) => v.lang.toLowerCase().startsWith(prefix)) ??
    // Marathi voices are rare; Hindi voices read Devanagari fine.
    (prefix === 'mr' ? voices.find((v) => v.lang.toLowerCase().startsWith('hi')) : undefined)
  )
}

/**
 * Spoken replies. Uses the server's natural voice (Azure TTS, POST /tts) when it is set up,
 * otherwise the browser's built-in voice. Once the server says "not set up" (503) we stop asking.
 */
export function useSpeechSynthesis() {
  const browserTts = typeof window !== 'undefined' && 'speechSynthesis' in window
  const supported = browserTts || typeof Audio !== 'undefined'
  const [enabled, setEnabled] = useState(() => localStorage.getItem('vb.speak') !== 'off')
  const [speaking, setSpeaking] = useState(false)
  const endRef = useRef<(() => void) | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const serverTts = useRef(true) // false after the server reports TTS is not configured
  const turn = useRef(0) // bumps on every speak/cancel so a late audio download is ignored

  const stopAll = useCallback(() => {
    turn.current += 1
    if (browserTts) window.speechSynthesis.cancel()
    const audio = audioRef.current
    if (audio) {
      audio.onended = audio.onerror = null
      audio.pause()
      URL.revokeObjectURL(audio.src)
      audioRef.current = null
    }
  }, [browserTts])

  useEffect(() => {
    localStorage.setItem('vb.speak', enabled ? 'on' : 'off')
    if (!enabled) stopAll()
  }, [enabled, stopAll])

  const cancel = useCallback(() => {
    endRef.current = null
    stopAll()
    setSpeaking(false)
  }, [stopAll])

  /** Speak `text`; `onDone` runs when finished (or immediately if speech is off/unavailable). */
  const speak = useCallback(
    (text: string, lang: 'en' | 'hi' | 'mr', onDone?: () => void) => {
      if (!supported || !enabled || !text.trim()) {
        onDone?.()
        return
      }
      stopAll()
      const mine = turn.current
      endRef.current = onDone ?? null
      const finish = () => {
        if (mine !== turn.current) return
        setSpeaking(false)
        const cb = endRef.current
        endRef.current = null
        cb?.()
      }
      const browserSpeak = () => {
        if (mine !== turn.current) return
        if (!browserTts) return finish()
        const utter = new SpeechSynthesisUtterance(text)
        utter.lang = TTS_LANG[lang]
        const voice = pickVoice(utter.lang)
        if (voice) utter.voice = voice
        utter.rate = 1
        utter.onend = finish
        utter.onerror = finish
        window.speechSynthesis.speak(utter)
      }
      setSpeaking(true)
      if (!serverTts.current) return browserSpeak()
      api
        .tts(text, lang)
        .then((blob) => {
          if (mine !== turn.current) return
          const audio = new Audio(URL.createObjectURL(blob))
          audioRef.current = audio
          audio.onended = () => {
            URL.revokeObjectURL(audio.src)
            audioRef.current = null
            finish()
          }
          audio.onerror = () => {
            audioRef.current = null
            browserSpeak()
          }
          return audio.play()
        })
        .catch((e: unknown) => {
          if (e instanceof ApiError && e.status === 503) serverTts.current = false
          browserSpeak()
        })
    },
    [browserTts, enabled, stopAll, supported],
  )

  return { supported, enabled, setEnabled, speaking, speak, cancel }
}
