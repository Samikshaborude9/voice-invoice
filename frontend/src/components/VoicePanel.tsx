import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Keyboard,
  Lightbulb,
  Loader2,
  Mic,
  MicOff,
  MessagesSquare,
  Send,
  Square,
  Volume2,
  VolumeX,
  XCircle,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import type { MicError } from '@/hooks/useSpeechRecognition'
import type { Invoice, Lang, ReplyMessage, VoiceReply } from '@/lib/types'

const EXAMPLES = [
  'Rahul ke liye sales bill banao',
  'Nexa 5kg don nag, 200 rupaye each, 18% GST',
  'Urea 3 bag, 1 free',
  'Urea ka daha takke discount do',
  'Freight pachaas rupaye',
  'Cash 500, baki udhaar',
  'Tax inclusive',
  'Batch change',
  'Undo last',
  'Save',
]

const MIC_ERRORS: Record<Exclude<MicError, null>, string> = {
  'not-allowed': 'Microphone is blocked. Allow it in the browser address bar, or type your command below.',
  network: 'Speech recognition needs an internet connection. You can type your command below.',
  unsupported: 'This browser has no speech recognition. Use Chrome or Edge, or type your command below.',
  'audio-capture': 'No microphone found. You can type your command below.',
  other: 'Voice recognition stopped. Try again, or type your command below.',
}

const MESSAGE_STYLE: Record<ReplyMessage['kind'], { box: string; icon: typeof CheckCircle2 }> = {
  success: { box: 'border-emerald-200 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-100', icon: CheckCircle2 },
  error: { box: 'border-red-200 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950/50 dark:text-red-100', icon: XCircle },
  question: { box: 'border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100', icon: HelpCircle },
  warning: { box: 'border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100', icon: AlertTriangle },
}

interface Props {
  invoice: Invoice
  reply: VoiceReply | null
  apiError: string | null
  busy: boolean
  listening: boolean
  interim: string
  micError: MicError
  supported: boolean
  language: Lang
  speaking: boolean
  speakEnabled: boolean
  onToggleSpeak: () => void
  handsFree: boolean
  onToggleHandsFree: () => void
  onMic: () => void
  onCommand: (text: string) => void
  /** Several commands in a row went nowhere: show "You can say…" help next to the mic. */
  struggling?: boolean
}

export function VoicePanel(p: Props) {
  const [typed, setTyped] = useState('')
  const pending = p.invoice.pending
  const status = p.listening ? 'listening' : p.busy ? 'working' : p.speaking ? 'speaking' : 'idle'

  const submit = () => {
    const text = typed.trim()
    if (!text) return
    setTyped('')
    p.onCommand(text)
  }

  return (
    <Card className="soft-shadow overflow-hidden rounded-2xl">
      <CardContent className="flex flex-col gap-4 p-4 sm:p-6">
        {/* ---------- microphone ---------- */}
        <div className="flex flex-col items-center gap-3">
          <div className="relative flex h-28 w-28 items-center justify-center">
            {status === 'speaking' && <span className="absolute inset-1 animate-pulse rounded-full bg-emerald-500/25" />}
            {p.listening && (
              <>
                <span className="mic-ring absolute inset-0 rounded-full bg-primary/40" />
                <span className="mic-ring absolute inset-0 rounded-full bg-primary/30 [animation-delay:0.5s]" />
              </>
            )}
            <button
              type="button"
              onClick={p.onMic}
              disabled={p.busy && !p.listening}
              aria-pressed={p.listening}
              aria-label={p.listening ? 'Stop listening' : p.speaking ? 'Interrupt and speak' : 'Start speaking'}
              className={cn(
                'relative z-10 flex h-24 w-24 items-center justify-center rounded-full text-white shadow-xl ring-4 ring-primary/15 transition',
                'focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-ring/50 active:scale-95 disabled:opacity-60',
                p.listening ? 'bg-red-600 hover:bg-red-700' : 'gradient-primary hover:brightness-110',
              )}
            >
              {status === 'working' ? (
                <Loader2 className="h-10 w-10 animate-spin" />
              ) : p.listening ? (
                <Square className="h-9 w-9 fill-current" />
              ) : p.micError || !p.supported ? (
                <MicOff className="h-10 w-10" />
              ) : (
                <Mic className="h-10 w-10" />
              )}
            </button>
          </div>

          <div className="text-center" aria-live="polite">
            <p className="flex items-center justify-center gap-2 text-lg font-semibold">
              {status === 'listening' && (
                <span className="flex h-5 items-center gap-0.5 text-red-600" aria-hidden>
                  {[0, 0.15, 0.3, 0.45, 0.6].map((d) => (
                    <span key={d} className="wave-bar !h-4 !w-[3px]" style={{ animationDelay: `${d}s` }} />
                  ))}
                </span>
              )}
              {status === 'listening'
                ? 'Listening...'
                : status === 'working'
                  ? 'Working on it...'
                  : status === 'speaking'
                    ? p.handsFree
                      ? 'Speaking... (tap to interrupt)'
                      : 'Speaking...'
                    : p.handsFree
                      ? 'Conversation mode: tap the mic or press Space'
                      : 'Tap the mic (or press Space) and speak'}
            </p>
            <p className="mx-auto mt-2 min-h-10 max-w-md rounded-2xl bg-muted/70 px-4 py-2 text-sm text-muted-foreground">
              {status === 'listening'
                ? p.interim || 'Say a command, e.g. "Rahul ke liye sales bill banao"'
                : p.speaking
                  ? 'Speaking...'
                  : reply_line(p.reply)}
            </p>
          </div>

          {p.language === 'auto' && (
            <p className="max-w-xs text-center text-xs text-muted-foreground">
              Auto detect listens for Hindi + English. Choose Marathi at the top to speak Marathi.
            </p>
          )}
          <div className="flex flex-wrap items-center justify-center gap-1">
            <Button
              variant={p.handsFree ? 'default' : 'outline'}
              size="sm"
              onClick={p.onToggleHandsFree}
              aria-pressed={p.handsFree}
              title="The mic opens again after every reply. Say 'bas' or 'stop' to end."
            >
              <MessagesSquare className="mr-1 h-4 w-4" />
              Conversation mode {p.handsFree ? 'on' : 'off'}
            </Button>
            <Button variant="ghost" size="sm" onClick={p.onToggleSpeak} className="text-muted-foreground" aria-pressed={p.speakEnabled}>
              {p.speakEnabled ? <Volume2 className="mr-1 h-4 w-4" /> : <VolumeX className="mr-1 h-4 w-4" />}
              Voice replies {p.speakEnabled ? 'on' : 'off'}
            </Button>
          </div>
          {p.handsFree && (
            <p className="max-w-xs text-center text-xs text-muted-foreground">
              Talk through the whole bill without touching anything. Say <b>"bas"</b> or <b>"stop"</b> to end.
            </p>
          )}
        </div>

        {/* ---------- microphone problems ---------- */}
        {(p.micError || !p.supported) && (
          <div role="alert" className="flex gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100">
            <Keyboard className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{MIC_ERRORS[p.micError ?? 'unsupported']}</span>
          </div>
        )}

        {/* ---------- recovery help after repeated misses ---------- */}
        {p.struggling && !pending && !p.listening && (
          <div className="fade-up rounded-xl border border-primary/30 bg-accent/60 p-3 text-sm">
            <p className="flex items-center gap-1.5 font-medium text-accent-foreground">
              <Lightbulb className="h-4 w-4" /> Having trouble? You can say…
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {EXAMPLES.slice(0, 4).map((e) => (
                <button
                  key={e}
                  type="button"
                  disabled={p.busy}
                  onClick={() => p.onCommand(e)}
                  className="min-h-10 rounded-full border bg-background px-3 py-2 text-xs transition hover:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                >
                  “{e}”
                </button>
              ))}
            </div>
            <p className="mt-2 text-xs text-muted-foreground">Speak close to the phone, one item at a time, or type the command below.</p>
          </div>
        )}

        {/* ---------- assistant replies ---------- */}
        <div className="flex flex-col gap-2" aria-live="polite">
          {p.apiError && <MessageRow kind="error" text={p.apiError} />}
          {p.reply?.messages.map((m, i) => (
            <MessageRow key={`${p.invoice.version}-${i}`} kind={m.kind} text={m.text} />
          ))}
        </div>

        {/* ---------- open question ---------- */}
        {pending && <PendingCard invoice={p.invoice} busy={p.busy} onCommand={p.onCommand} />}

        {/* ---------- typing fallback ---------- */}
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            submit()
          }}
        >
          <Input
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder="Or type a command (Hindi / Marathi / English)"
            aria-label="Type a billing command"
            className="h-11"
            disabled={p.busy}
          />
          <Button type="submit" size="lg" className="h-11 px-4" disabled={p.busy || !typed.trim()}>
            <Send className="h-4 w-4" />
            <span className="sr-only sm:not-sr-only sm:ml-2">Send</span>
          </Button>
        </form>

        <p className="-mb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">Try saying</p>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((e) => (
            <button
              key={e}
              type="button"
              disabled={p.busy}
              onClick={() => p.onCommand(e)}
              className="min-h-10 rounded-full border bg-background px-3 py-2 text-xs text-muted-foreground transition hover:-translate-y-px hover:border-primary hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
            >
              {e}
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

function reply_line(reply: VoiceReply | null) {
  if (!reply) return 'Your words appear here as they are recognised.'
  return reply.transcript ? `You said: “${reply.transcript}”` : 'Nothing was heard.'
}

function MessageRow({ kind, text }: ReplyMessage) {
  const style = MESSAGE_STYLE[kind]
  const Icon = style.icon
  return (
    <div className={cn('fade-up flex items-start gap-2 rounded-2xl rounded-tl-sm border px-3 py-2 text-sm font-medium', style.box)}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{text}</span>
    </div>
  )
}

function PendingCard({ invoice, busy, onCommand }: { invoice: Invoice; busy: boolean; onCommand: (t: string) => void }) {
  const pending = invoice.pending!
  const choose = pending.kind === 'product' || pending.kind === 'party' || pending.kind === 'batch' || pending.kind === 'receipt_party'
  const yesLabel = { confirm_save: 'Yes, save bill', confirm_delete: 'Yes, delete', receipt_confirm: 'Yes, save', receipt_reverse: 'Yes, reverse' } as const
  const yesNo = pending.kind in yesLabel ? yesLabel[pending.kind as keyof typeof yesLabel] : null
  return (
    <div className="fade-up rounded-xl border-2 border-amber-300 bg-amber-50/60 p-3 dark:border-amber-700 dark:bg-amber-950/30">
      <p className="mb-2 flex items-start gap-2 text-sm font-semibold text-amber-950 dark:text-amber-100">
        <HelpCircle className="mt-0.5 h-4 w-4 shrink-0" />
        {pending.prompt}
      </p>
      <div className="flex flex-wrap gap-2">
        {choose &&
          pending.options.map((o) => (
            <Button key={o.index} variant="outline" className="h-11 bg-background" disabled={busy} onClick={() => onCommand(String(o.index))}>
              <span className="mr-2 flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
                {o.index}
              </span>
              {o.label}
            </Button>
          ))}
        {pending.kind === 'quantity' &&
          [1, 2, 5, 10, 25].map((n) => (
            <Button key={n} variant="outline" className="h-11 min-w-12 bg-background" disabled={busy} onClick={() => onCommand(String(n))}>
              {n}
            </Button>
          ))}
        {yesNo && (
          <>
            <Button className="h-11 px-6" disabled={busy} onClick={() => onCommand('Yes')}>
              {yesNo}
            </Button>
            <Button variant="outline" className="h-11 bg-background px-6" disabled={busy} onClick={() => onCommand('No')}>
              No
            </Button>
          </>
        )}
        {choose && (
          <Button variant="ghost" className="h-11" disabled={busy} onClick={() => onCommand('No')}>
            Cancel
          </Button>
        )}
      </div>
    </div>
  )
}
