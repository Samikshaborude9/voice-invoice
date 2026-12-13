import { Bot, Maximize2, Minus, X } from 'lucide-react'
import { useState } from 'react'
import type { AgentMessage, AgentStatus } from '@/hooks/useAgent'
import type { MicError } from '@/hooks/useSpeechRecognition'
import { AgentActivity, Composer, ConfirmBar, MessageList, MIC_ERROR_TEXT } from './AgentChat'

interface Props {
  messages: AgentMessage[]
  status: AgentStatus
  activity: string
  pending: { prompt: string } | null
  listening: boolean
  interim: string
  micSupported: boolean
  micError: MicError
  speaking: boolean
  onStopSpeaking: () => void
  onMic: () => void
  onSend: (text: string) => void
  onConfirm: () => void
  onCancel: () => void
  onOpenPage: () => void
  onClose: () => void
}

/** Compact agent panel shown on other pages after the agent took the user there, so guidance continues. */
export function AgentDock(p: Props) {
  const [min, setMin] = useState(false)
  const busy = p.status === 'thinking' || p.status === 'acting'
  const recent = p.messages.slice(-6)
  return (
    <section
      aria-label="AI Agent"
      className="soft-shadow fade-up fixed bottom-5 right-20 z-30 flex w-[min(22rem,calc(100vw-6rem))] flex-col overflow-hidden rounded-2xl border bg-card"
    >
      <header className="flex items-center gap-2 border-b px-3 py-2">
        <Bot className="h-4 w-4 text-primary" />
        <h2 className="flex-1 truncate text-sm font-semibold">AI Agent</h2>
        <button type="button" onClick={p.onOpenPage} aria-label="Open the AI Agent page" title="Open full page" className="rounded-md p-1 text-muted-foreground hover:text-foreground">
          <Maximize2 className="h-3.5 w-3.5" />
        </button>
        <button type="button" onClick={() => setMin(!min)} aria-label={min ? 'Expand' : 'Minimise'} className="rounded-md p-1 text-muted-foreground hover:text-foreground">
          <Minus className="h-3.5 w-3.5" />
        </button>
        <button type="button" onClick={p.onClose} aria-label="Close agent panel" className="rounded-md p-1 text-muted-foreground hover:text-foreground">
          <X className="h-3.5 w-3.5" />
        </button>
      </header>
      {!min && (
        <div className="max-h-[min(18rem,40svh)] overflow-y-auto px-3 py-2">
          <MessageList messages={recent} onSuggestion={busy ? undefined : p.onSend} compact />
        </div>
      )}
      <div className="space-y-2 border-t p-2.5">
        {p.pending && <ConfirmBar prompt={p.pending.prompt} onConfirm={p.onConfirm} onCancel={p.onCancel} busy={busy} />}
        {p.micError && <p className="text-xs text-amber-700 dark:text-amber-400">{MIC_ERROR_TEXT[p.micError]}</p>}
        <AgentActivity status={p.status} activity={p.activity} listening={p.listening} interim={p.interim} speaking={p.speaking} />
        <Composer
          compact
          busy={busy}
          listening={p.listening}
          micSupported={p.micSupported}
          speaking={p.speaking}
          onMic={p.onMic}
          onStopSpeaking={p.onStopSpeaking}
          onSend={p.onSend}
        />
      </div>
    </section>
  )
}
