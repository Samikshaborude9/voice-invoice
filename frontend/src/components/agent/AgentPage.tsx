import { Bot, Eraser, Sparkles, Volume2, VolumeX } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import type { AgentMessage, AgentStatus } from '@/hooks/useAgent'
import type { MicError } from '@/hooks/useSpeechRecognition'
import { AgentActivity, Composer, ConfirmBar, MessageList, MIC_ERROR_TEXT } from './AgentChat'

export const SUGGESTED_PROMPTS = [
  'How do I create a sales invoice?',
  'Take me to the customer management page.',
  'Help me create a purchase invoice.',
  'Show me how to check inventory.',
  'Where can I find sales reports?',
]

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
  speakEnabled: boolean
  languageLabel: string
  onToggleSpeak: () => void
  onStopSpeaking: () => void
  onMic: () => void
  onSend: (text: string) => void
  onConfirm: () => void
  onCancel: () => void
  onClear: () => void
}

export function AgentPage(p: Props) {
  const busy = p.status === 'thinking' || p.status === 'acting'
  const empty = p.messages.length === 0
  return (
    <div className="mx-auto flex h-[calc(100svh-8.5rem)] min-h-[28rem] max-w-3xl flex-col gap-4">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="gradient-primary flex h-11 w-11 items-center justify-center rounded-2xl text-white shadow-sm">
            <Bot className="h-6 w-6" />
          </span>
          <div>
            <h2 className="text-2xl font-bold tracking-tight">AI Agent</h2>
            <p className="text-sm text-muted-foreground">Your intelligent assistant to navigate and manage your application.</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="outline" className="hidden sm:inline-flex">
            {p.languageLabel}
          </Badge>
          <Button variant="outline" size="sm" onClick={p.onToggleSpeak} aria-pressed={p.speakEnabled} title={p.speakEnabled ? 'Turn off spoken replies' : 'Turn on spoken replies'}>
            {p.speakEnabled ? <Volume2 /> : <VolumeX />}
            <span className="hidden sm:inline">{p.speakEnabled ? 'Voice on' : 'Voice off'}</span>
          </Button>
          <Button variant="ghost" size="sm" onClick={p.onClear} disabled={empty || busy} title="Clear conversation">
            <Eraser />
            <span className="hidden sm:inline">Clear</span>
          </Button>
        </div>
      </header>

      <Card className="soft-shadow flex min-h-0 flex-1 flex-col rounded-2xl py-0">
        <CardContent className="min-h-0 flex-1 overflow-y-auto p-4 sm:p-6">
          {empty ? (
            <div className="flex h-full flex-col items-center justify-center gap-5 text-center">
              <span className="flex h-16 w-16 items-center justify-center rounded-full bg-accent text-primary">
                <Sparkles className="h-8 w-8" />
              </span>
              <p className="max-w-md text-base">
                Hi! I'm your AI assistant. You can ask me anything about this application or tell me what you want to do. I'll help you get it done.
              </p>
              <div className="flex max-w-xl flex-wrap justify-center gap-2">
                {SUGGESTED_PROMPTS.map((s) => (
                  <button key={s} type="button" onClick={() => p.onSend(s)} disabled={busy} className="rounded-full border bg-card px-3.5 py-1.5 text-sm transition hover:border-primary/50 hover:bg-accent">
                    {s}
                  </button>
                ))}
              </div>
              <p className="text-xs text-muted-foreground">Tap the mic to talk, in English, Hindi or Marathi.</p>
            </div>
          ) : (
            <MessageList messages={p.messages} onSuggestion={busy ? undefined : p.onSend} />
          )}
        </CardContent>

        <div className="space-y-2 border-t p-3 sm:p-4">
          {p.pending && <ConfirmBar prompt={p.pending.prompt} onConfirm={p.onConfirm} onCancel={p.onCancel} busy={busy} />}
          {p.micError && <p className="text-xs text-amber-700 dark:text-amber-400">{MIC_ERROR_TEXT[p.micError]}</p>}
          <AgentActivity status={p.status} activity={p.activity} listening={p.listening} interim={p.interim} speaking={p.speaking} />
          <Composer
            busy={busy}
            listening={p.listening}
            micSupported={p.micSupported}
            speaking={p.speaking}
            onMic={p.onMic}
            onStopSpeaking={p.onStopSpeaking}
            onSend={p.onSend}
          />
        </div>
      </Card>
    </div>
  )
}
