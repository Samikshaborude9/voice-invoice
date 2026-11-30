import { useCallback, useEffect, useRef, useState } from 'react'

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

export function useSpeechSynthesis() {
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window
  const [enabled, setEnabled] = useState(() => localStorage.getItem('vb.speak') !== 'off')
  const [speaking, setSpeaking] = useState(false)
  const endRef = useRef<(() => void) | null>(null)

  useEffect(() => {
    localStorage.setItem('vb.speak', enabled ? 'on' : 'off')
    if (!enabled && supported) window.speechSynthesis.cancel()
  }, [enabled, supported])

  const cancel = useCallback(() => {
    if (!supported) return
    endRef.current = null
    window.speechSynthesis.cancel()
    setSpeaking(false)
  }, [supported])

  /** Speak `text`; `onDone` runs when finished (or immediately if speech is off/unavailable). */
  const speak = useCallback(
    (text: string, lang: 'en' | 'hi' | 'mr', onDone?: () => void) => {
      if (!supported || !enabled || !text.trim()) {
        onDone?.()
        return
      }
      window.speechSynthesis.cancel()
      const utter = new SpeechSynthesisUtterance(text)
      utter.lang = TTS_LANG[lang]
      const voice = pickVoice(utter.lang)
      if (voice) utter.voice = voice
      utter.rate = 1
      const finish = () => {
        setSpeaking(false)
        const cb = endRef.current
        endRef.current = null
        cb?.()
      }
      endRef.current = onDone ?? null
      utter.onend = finish
      utter.onerror = finish
      setSpeaking(true)
      window.speechSynthesis.speak(utter)
    },
    [enabled, supported],
  )

  return { supported, enabled, setEnabled, speaking, speak, cancel }
}
