import { useCallback, useEffect, useRef, useState } from 'react'
import { AudioLines, Boxes, CheckCircle2, Mic, Moon, ReceiptText, Square, Sun } from 'lucide-react'
import { useTheme } from 'next-themes'
import { BillsTab } from '@/components/BillsTab'
import { CatalogTab } from '@/components/CatalogTab'
import { InvoicePreview } from '@/components/InvoicePreview'
import { VoicePanel } from '@/components/VoicePanel'
import { Skeleton } from '@/components/ui/skeleton'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useBilling } from '@/hooks/useBilling'
import { RECOGNITION_LANG, useSpeechRecognition } from '@/hooks/useSpeechRecognition'
import { useSpeechSynthesis } from '@/hooks/useSpeechSynthesis'
import { api } from '@/lib/api'
import type { Lang, Party } from '@/lib/types'

const LANGUAGES: { value: Lang; label: string }[] = [
  { value: 'auto', label: 'Auto detect' },
  { value: 'en', label: 'English' },
  { value: 'hi', label: 'हिन्दी' },
  { value: 'mr', label: 'मराठी' },
]

export default function App() {
  const { resolvedTheme, setTheme } = useTheme()
  const [language, setLanguage] = useState<Lang>(() => (localStorage.getItem('vb.lang') as Lang) || 'auto')
  const [parties, setParties] = useState<Party[]>([])
  const [refreshKey, setRefreshKey] = useState(0)
  const billing = useBilling(language)
  const tts = useSpeechSynthesis()
  const emptyStreak = useRef(0)
  const [tab, setTab] = useState('billing')

  useEffect(() => {
    localStorage.setItem('vb.lang', language)
  }, [language])
  useEffect(() => {
    api.parties().then(setParties).catch(() => undefined)
  }, [])

  // Forward-declared so the recognizer's "final" callback can reach the latest handler.
  const handleSpeechRef = useRef<(text: string) => void>(() => undefined)
  const recognition = useSpeechRecognition((text) => handleSpeechRef.current(text))

  const startListening = useCallback(() => {
    tts.cancel()
    recognition.start(RECOGNITION_LANG[language])
  }, [language, recognition, tts])

  const run = useCallback(
    async (text: string, source: 'voice' | 'typed') => {
      tts.cancel()
      emptyStreak.current = source === 'voice' && !text.trim() ? emptyStreak.current + 1 : 0
      const reply = await billing.send(text, source)
      if (!reply) return
      if (reply.status === 'saved' || reply.status === 'deleted') setRefreshKey((k) => k + 1)
      // After a question, listen again hands-free (but not forever if the shop is just noisy).
      const askedBack = reply.status === 'clarify' || reply.status === 'confirm'
      const relisten = source === 'voice' && askedBack && emptyStreak.current < 2 && recognition.supported
      tts.speak(reply.speak, reply.lang, relisten ? () => recognition.start(RECOGNITION_LANG[language]) : undefined)
    },
    [billing, language, recognition, tts],
  )

  useEffect(() => {
    handleSpeechRef.current = (text) => void run(text, 'voice')
  }, [run])

  const onMic = () => (recognition.listening ? recognition.stop() : startListening())
  const onCommand = (text: string) => void run(text, 'typed')

  const invoice = billing.invoice

  return (
    <div className="min-h-svh bg-background pb-24 lg:pb-0">
      <header className="glass sticky top-0 z-20 border-b">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
          <div className="flex items-center gap-2">
            <span className="gradient-primary flex h-10 w-10 items-center justify-center rounded-xl text-white shadow-md">
              <AudioLines className="h-5 w-5" />
            </span>
            <div className="leading-tight">
              <h1 className="text-lg font-bold tracking-tight">VoiceBill</h1>
              <p className="hidden text-xs text-muted-foreground sm:block">Speak. Review. Save.</p>
            </div>
          </div>

          <div className="ml-auto flex flex-wrap items-center gap-2 sm:gap-3">
            {invoice && (
              <ToggleGroup
                type="single"
                value={invoice.bill_type.startsWith('SALES') ? 'SALES' : 'PURCHASE'}
                onValueChange={(v) => v && v !== invoice.bill_type && void billing.patch({ bill_type: v as 'SALES' | 'PURCHASE' })}
                variant="outline"
                aria-label="Bill type"
                disabled={invoice.status !== 'DRAFT' || billing.busy || invoice.bill_type.endsWith('_RETURN')}
              >
                <ToggleGroupItem value="SALES" className="h-10 px-4 data-[state=on]:bg-primary data-[state=on]:text-primary-foreground">
                  Sales
                </ToggleGroupItem>
                <ToggleGroupItem value="PURCHASE" className="h-10 px-4 data-[state=on]:bg-primary data-[state=on]:text-primary-foreground">
                  Purchase
                </ToggleGroupItem>
              </ToggleGroup>
            )}
            <Select value={language} onValueChange={(v) => setLanguage(v as Lang)}>
              <SelectTrigger className="h-10 w-36" aria-label="Spoken language">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {LANGUAGES.map((l) => (
                  <SelectItem key={l.value} value={l.value}>
                    {l.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <button
              type="button"
              onClick={() => setTheme(resolvedTheme === 'dark' ? 'light' : 'dark')}
              aria-label="Toggle dark mode"
              className="flex h-10 w-10 items-center justify-center rounded-lg border bg-background text-muted-foreground transition hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring active:scale-95"
            >
              {resolvedTheme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-5">
        <Tabs value={tab} onValueChange={setTab} className="gap-4">
          <TabsList className="h-11 w-full rounded-xl p-1 sm:w-fit">
            <TabsTrigger value="billing" className="gap-1.5 px-4 data-active:text-primary data-active:shadow-sm">
              <AudioLines className="h-4 w-4" /> Billing
            </TabsTrigger>
            <TabsTrigger value="bills" className="gap-1.5 px-4 data-active:text-primary data-active:shadow-sm">
              <ReceiptText className="h-4 w-4" /> Saved bills
            </TabsTrigger>
            <TabsTrigger value="catalog" className="gap-1.5 px-4 data-active:text-primary data-active:shadow-sm">
              <Boxes className="h-4 w-4" /> Catalog
            </TabsTrigger>
          </TabsList>

          <TabsContent value="billing" className="fade-up">
            {!invoice ? (
              <div className="grid gap-4 lg:grid-cols-2">
                <Skeleton className="h-96" />
                <Skeleton className="h-96" />
              </div>
            ) : (
              <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
                {invoice.status === 'DRAFT' ? (
                  <VoicePanel
                    invoice={invoice}
                    reply={billing.reply}
                    apiError={billing.error}
                    busy={billing.busy}
                    listening={recognition.listening}
                    interim={recognition.interim}
                    micError={recognition.error}
                    supported={recognition.supported}
                    language={language}
                    speaking={tts.speaking}
                    speakEnabled={tts.enabled}
                    onToggleSpeak={() => tts.setEnabled(!tts.enabled)}
                    onMic={onMic}
                    onCommand={onCommand}
                  />
                ) : (
                  <SavedCard number={invoice.bill_number} message={billing.reply?.speak} />
                )}
                <InvoicePreview
                  invoice={invoice}
                  parties={parties}
                  busy={billing.busy}
                  onPatch={(body) => void billing.patch(body)}
                  onCommand={onCommand}
                  onNew={() => void billing.startNew()}
                />
              </div>
            )}
          </TabsContent>

          <TabsContent value="bills" className="fade-up">
            <BillsTab
              refreshKey={refreshKey}
              onReturn={(inv) => {
                billing.adopt(inv)
                setTab('billing')
              }}
            />
          </TabsContent>
          <TabsContent value="catalog" className="fade-up">
            <CatalogTab refreshKey={refreshKey} parties={parties} />
          </TabsContent>
        </Tabs>
      </main>

      {invoice?.status === 'DRAFT' && recognition.supported && (
        <FloatingMic listening={recognition.listening} busy={billing.busy} interim={recognition.interim} onMic={onMic} />
      )}
    </div>
  )
}

/** Small screens: keep the mic reachable while the owner scrolls through the bill. */
function FloatingMic(p: { listening: boolean; busy: boolean; interim: string; onMic: () => void }) {
  return (
    <div className="fixed inset-x-0 bottom-0 z-30 flex items-end justify-end gap-3 p-4 lg:hidden">
      {p.listening && (
        <div
          role="status"
          className="max-w-[70%] flex-1 rounded-2xl border bg-background px-4 py-3 text-sm shadow-lg"
        >
          <p className="text-xs font-semibold text-red-600">Listening...</p>
          <p>{p.interim || 'Speak now'}</p>
        </div>
      )}
      <button
        type="button"
        onClick={p.onMic}
        disabled={p.busy && !p.listening}
        aria-label={p.listening ? 'Stop listening' : 'Start speaking'}
        className={`flex h-16 w-16 shrink-0 items-center justify-center rounded-full text-white shadow-xl transition active:scale-95 disabled:opacity-60 ${
          p.listening ? 'bg-red-600' : 'gradient-primary'
        }`}
      >
        {p.listening ? <Square className="h-7 w-7 fill-current" /> : <Mic className="h-7 w-7" />}
      </button>
    </div>
  )
}

function SavedCard({ number, message }: { number: string | null; message?: string }) {
  return (
    <div className="soft-shadow flex flex-col items-center gap-2 rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-8 text-center text-emerald-900 dark:border-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-100">
      <CheckCircle2 className="pop h-14 w-14 text-emerald-600 dark:text-emerald-400" />
      <p className="text-sm font-medium">Bill saved</p>
      <p className="font-mono text-3xl font-bold">{number}</p>
      {message && <p className="text-sm opacity-80">{message}</p>}
      <p className="text-xs opacity-70">Stock has been updated. Tap “Start new bill” to continue.</p>
    </div>
  )
}
