import { useEffect, useRef, useState } from 'react'
import { Bot, Loader2, Mic, Send, Square, Volume2, VolumeX, X } from 'lucide-react'

export interface ChatLine {
  id: number
  who: 'you' | 'agent'
  text: string
}

interface Props {
  open: boolean
  onOpenChange: (o: boolean) => void
  lines: ChatLine[]
  busy: boolean
  listening: boolean
  interim: string
  micSupported: boolean
  speakEnabled: boolean
  onToggleSpeak: () => void
  onMic: () => void
  onSend: (text: string) => void
}

const TRY = ['Who owes us the most money?', 'Aaj ki sales kitni hai?', 'Rahul ke liye sales bill banao']

/** Rallic-style round button bottom-right that opens the voice agent on any screen. */
export function Assistant(p: Props) {
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth' })
  }, [p.lines, p.open])

  const send = (t: string) => {
    if (!t.trim()) return
    p.onSend(t.trim())
    setText('')
  }

  return (
    <>
      {p.open && (
        <section aria-label="Voice assistant" className="soft-shadow fixed bottom-24 right-4 z-40 flex h-[min(34rem,calc(100svh-8rem))] w-[min(24rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border bg-card fade-up">
          <header className="flex items-center gap-2 border-b px-4 py-3">
            <Bot className="h-4 w-4 text-primary" />
            <h2 className="flex-1 text-sm font-semibold">Assistant</h2>
            <button type="button" onClick={p.onToggleSpeak} aria-label={p.speakEnabled ? 'Mute replies' : 'Speak replies'} className="rounded-md p-1.5 text-muted-foreground hover:text-foreground">
              {p.speakEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
            </button>
            <button type="button" onClick={() => p.onOpenChange(false)} aria-label="Close assistant" className="rounded-md p-1.5 text-muted-foreground hover:text-foreground">
              <X className="h-4 w-4" />
            </button>
          </header>

          <div className="flex-1 space-y-2 overflow-y-auto px-4 py-3 text-sm" aria-live="polite">
            {p.lines.length === 0 && (
              <div className="space-y-2 text-muted-foreground">
                <p>Say or type a command or a question, in Hindi, Marathi or English.</p>
                <div className="flex flex-wrap gap-2">
                  {TRY.map((t) => (
                    <button key={t} type="button" onClick={() => send(t)} className="rounded-full border bg-secondary px-3 py-1 text-xs text-foreground hover:bg-accent">
                      {t}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {p.lines.map((l) => (
              <div key={l.id} className={`flex ${l.who === 'you' ? 'justify-end' : 'justify-start'}`}>
                <p className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-2 ${l.who === 'you' ? 'bg-primary text-primary-foreground' : 'bg-secondary'}`}>{l.text}</p>
              </div>
            ))}
            {p.busy && (
              <p className="flex items-center gap-2 text-muted-foreground">
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> Working…
              </p>
            )}
            {p.listening && <p className="text-xs font-semibold text-red-500">Listening… {p.interim}</p>}
            <div ref={end} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              send(text)
            }}
            className="flex items-center gap-2 border-t p-3"
          >
            {p.micSupported && (
              <button
                type="button"
                onClick={p.onMic}
                aria-label={p.listening ? 'Stop listening' : 'Start speaking'}
                className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white ${p.listening ? 'bg-red-600' : 'gradient-primary'}`}
              >
                {p.listening ? <Square className="h-4 w-4 fill-current" /> : <Mic className="h-4 w-4" />}
              </button>
            )}
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Type a command or question…"
              aria-label="Message the assistant"
              className="h-10 min-w-0 flex-1 rounded-lg border bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            <button type="submit" disabled={!text.trim() || p.busy} aria-label="Send" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border text-muted-foreground hover:text-foreground disabled:opacity-40">
              <Send className="h-4 w-4" />
            </button>
          </form>
        </section>
      )}
      <button
        type="button"
        onClick={() => p.onOpenChange(!p.open)}
        aria-label={p.open ? 'Close assistant' : 'Open voice assistant'}
        className="fixed bottom-5 right-4 z-40 flex h-14 w-14 items-center justify-center rounded-full bg-foreground text-background shadow-xl transition hover:scale-105 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {p.listening && <span className="mic-ring absolute inset-0 rounded-full bg-primary/50" />}
        <Bot className="relative h-6 w-6" />
      </button>
    </>
  )
}
