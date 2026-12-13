import { useEffect, useRef, useState } from 'react'
import { AlertCircle, Bot, CheckCircle2, Loader2, Mic, Send, Square, VolumeX, XCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import type { AgentMessage, AgentStatus } from '@/hooks/useAgent'
import type { MicError } from '@/hooks/useSpeechRecognition'
import { cn } from '@/lib/utils'

export const MIC_ERROR_TEXT: Record<Exclude<MicError, null>, string> = {
  'not-allowed': 'Microphone permission was denied. Allow it in the browser address bar, or type your request instead.',
  'audio-capture': 'No microphone was found. Connect one, or type your request instead.',
  network: "Speech recognition couldn't reach its service. Check your connection, or type instead.",
  unsupported: "This browser can't do speech recognition. Please type your request.",
  other: "I couldn't hear that properly. Tap the mic and try again, or type instead.",
}

/** The conversation: user / agent bubbles, action status lines and errors. */
export function MessageList({ messages, onSuggestion, compact = false }: { messages: AgentMessage[]; onSuggestion?: (t: string) => void; compact?: boolean }) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages])
  const last = messages[messages.length - 1]
  return (
    <div className={cn('flex flex-col gap-2', compact ? 'text-sm' : 'text-[0.95rem]')} aria-live="polite">
      {messages.map((m) => {
        if (m.role === 'user')
          return (
            <div key={m.id} className="flex justify-end">
              <p className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-primary px-3.5 py-2 text-primary-foreground">
                {m.source === 'voice' && <Mic className="mr-1 inline h-3.5 w-3.5 opacity-80" />}
                {m.text}
              </p>
            </div>
          )
        if (m.role === 'agent')
          return (
            <div key={m.id} className="flex flex-col items-start gap-2">
              <div className="flex max-w-[90%] gap-2">
                {!compact && (
                  <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent text-primary">
                    <Bot className="h-4 w-4" />
                  </span>
                )}
                <p className="whitespace-pre-wrap rounded-2xl rounded-bl-md bg-secondary px-3.5 py-2">{m.text}</p>
              </div>
              {m === last && m.suggestions && m.suggestions.length > 0 && onSuggestion && (
                <div className={cn('flex flex-wrap gap-2', !compact && 'pl-9')}>
                  {m.suggestions.map((s) => (
                    <button key={s} type="button" onClick={() => onSuggestion(s)} className="rounded-full border bg-card px-3 py-1 text-xs hover:bg-accent">
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )
        if (m.role === 'status')
          return (
            <p key={m.id} className={cn('flex items-center gap-1.5 text-xs', compact ? '' : 'pl-9', m.ok ? 'text-muted-foreground' : 'text-amber-600 dark:text-amber-400')}>
              {m.ok ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> : <XCircle className="h-3.5 w-3.5" />}
              {m.text}
            </p>
          )
        return (
          <p key={m.id} className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900 dark:border-red-900 dark:bg-red-950/50 dark:text-red-100">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            {m.text}
          </p>
        )
      })}
      <div ref={end} />
    </div>
  )
}

const STATUS_TEXT: Record<AgentStatus, string> = {
  idle: '',
  thinking: 'Processing your request…',
  acting: 'Performing action…',
  confirming: 'Waiting for confirmation…',
}

/** One line telling the user what the agent is doing right now. */
export function AgentActivity({ status, activity, listening, interim, speaking }: { status: AgentStatus; activity: string; listening: boolean; interim: string; speaking: boolean }) {
  const text = listening ? `Listening… ${interim}` : activity || STATUS_TEXT[status] || (speaking ? 'Speaking…' : '')
  if (!text) return null
  return (
    <p className={cn('flex items-center gap-2 text-xs font-medium', listening ? 'text-red-500' : 'text-muted-foreground')} role="status">
      {listening ? <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" /> : status !== 'idle' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
      <span className="truncate">{text}</span>
    </p>
  )
}

export function ConfirmBar({ prompt, onConfirm, onCancel, busy }: { prompt: string; onConfirm: () => void; onCancel: () => void; busy: boolean }) {
  return (
    <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-3 text-sm text-amber-950 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-100">
      <p className="mb-2 font-medium">{prompt}</p>
      <div className="flex gap-2">
        <Button size="sm" onClick={onConfirm} disabled={busy}>
          Yes, go ahead
        </Button>
        <Button size="sm" variant="outline" onClick={onCancel} disabled={busy}>
          Cancel
        </Button>
      </div>
    </div>
  )
}

interface ComposerProps {
  busy: boolean
  listening: boolean
  micSupported: boolean
  speaking: boolean
  onMic: () => void
  onStopSpeaking: () => void
  onSend: (text: string) => void
  compact?: boolean
}

/** Text box + send, mic and stop-speaking buttons. */
export function Composer({ busy, listening, micSupported, speaking, onMic, onStopSpeaking, onSend, compact = false }: ComposerProps) {
  const [text, setText] = useState('')
  const submit = () => {
    if (!text.trim() || busy) return
    onSend(text.trim())
    setText('')
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        submit()
      }}
      className="flex items-center gap-2"
    >
      {micSupported && (
        <button
          type="button"
          onClick={onMic}
          aria-label={listening ? 'Stop listening' : 'Speak to the agent'}
          title={listening ? 'Stop listening' : 'Speak to the agent'}
          className={cn(
            'relative flex shrink-0 items-center justify-center rounded-full text-white transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
            compact ? 'h-10 w-10' : 'h-12 w-12',
            listening ? 'bg-red-600' : 'gradient-primary',
          )}
        >
          {listening && <span className="mic-ring absolute inset-0 rounded-full bg-red-500/50" />}
          {listening ? <Square className="relative h-4 w-4 fill-current" /> : <Mic className="relative h-5 w-5" />}
        </button>
      )}
      <input
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={500}
        placeholder={compact ? 'Ask the agent…' : 'Ask anything, or tell me what to do…'}
        aria-label="Message the AI agent"
        className={cn(
          'min-w-0 flex-1 rounded-xl border bg-background px-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
          compact ? 'h-10 text-sm' : 'h-12',
        )}
      />
      {speaking && (
        <Button type="button" variant="outline" size={compact ? 'icon' : 'icon-lg'} onClick={onStopSpeaking} aria-label="Stop speaking" title="Stop speaking">
          <VolumeX />
        </Button>
      )}
      <Button type="submit" size={compact ? 'icon' : 'icon-lg'} disabled={!text.trim() || busy} aria-label="Send" className={compact ? '' : 'h-12 w-12'}>
        <Send />
      </Button>
    </form>
  )
}
