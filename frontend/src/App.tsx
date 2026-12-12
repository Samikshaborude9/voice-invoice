import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2 } from 'lucide-react'
import { BillsTab } from '@/components/BillsTab'
import { CatalogTab } from '@/components/CatalogTab'
import { Dashboard } from '@/components/Dashboard'
import { InvoicePreview } from '@/components/InvoicePreview'
import { MastersTab } from '@/components/MastersTab'
import { SettingsPage } from '@/components/SettingsPage'
import { VoicePanel } from '@/components/VoicePanel'
import { Assistant, type ChatLine } from '@/components/shell/Assistant'
import { AppShell } from '@/components/shell/AppShell'
import { Skeleton } from '@/components/ui/skeleton'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useBilling } from '@/hooks/useBilling'
import { RECOGNITION_LANG, useSpeechRecognition } from '@/hooks/useSpeechRecognition'
import { useSpeechSynthesis } from '@/hooks/useSpeechSynthesis'
import { api } from '@/lib/api'
import { useRoute, type RouteId } from '@/lib/routes'
import type { ItemInput, Lang, Party, Product, StockLocation } from '@/lib/types'

const LANGUAGES: { value: Lang; label: string }[] = [
  { value: 'auto', label: 'Auto detect' },
  { value: 'en', label: 'English' },
  { value: 'hi', label: 'हिन्दी' },
  { value: 'mr', label: 'मराठी' },
]
const BILLING_ROUTES: RouteId[] = ['invoices', 'bills']

export default function App() {
  const [route, navigate] = useRoute()
  const [language, setLanguage] = useState<Lang>(() => (localStorage.getItem('vb.lang') as Lang) || 'auto')
  const [parties, setParties] = useState<Party[]>([])
  const [locations, setLocations] = useState<StockLocation[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [firmName, setFirmName] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [assistantOpen, setAssistantOpen] = useState(false)
  const [chat, setChat] = useState<ChatLine[]>([])
  const chatId = useRef(0)
  const billing = useBilling(language)
  const tts = useSpeechSynthesis()
  const emptyStreak = useRef(0)

  const say = useCallback((who: ChatLine['who'], text: string) => {
    setChat((c) => [...c.slice(-40), { id: ++chatId.current, who, text }])
  }, [])

  useEffect(() => {
    localStorage.setItem('vb.lang', language)
  }, [language])
  // Customers, suppliers and stock locations feed the bill header; reload after any master change.
  useEffect(() => {
    api.parties().then(setParties).catch(() => undefined)
    api.locations().then(setLocations).catch(() => undefined)
    api.products().then(setProducts).catch(() => undefined)
    api.firm().then((f) => setFirmName(f.firm_name)).catch(() => undefined)
  }, [refreshKey])

  const invoice = billing.invoice

  // Opening "Invoices" or "Bills" with an empty draft switches the draft to that kind.
  const switched = useRef('')
  useEffect(() => {
    if (!invoice || invoice.status !== 'DRAFT' || invoice.items.length > 0 || billing.busy) return
    const want = route === 'bills' ? 'PURCHASE' : route === 'invoices' ? 'SALES' : null
    const key = `${invoice.id}:${route}`
    if (want && invoice.bill_type !== want && !invoice.bill_type.endsWith('_RETURN') && switched.current !== key) {
      switched.current = key // once per draft and screen, so a failed switch cannot loop
      void billing.patch({ bill_type: want })
    }
  }, [route, invoice, billing])

  // Forward-declared so the recognizer's "final" callback can reach the latest handler.
  const handleSpeechRef = useRef<(text: string) => void>(() => undefined)
  const recognition = useSpeechRecognition((text) => handleSpeechRef.current(text))

  const startListening = useCallback(() => {
    tts.cancel()
    recognition.start(RECOGNITION_LANG[language])
  }, [language, recognition, tts])

  /** A business question ("who owes us the most?") answered without touching the bill; null = not a question. */
  const askOnly = useCallback(async (text: string): Promise<string | null> => {
    try {
      const res = await api.ask(text)
      return res.matched ? res.answer : null
    } catch {
      return null
    }
  }, [])

  const run = useCallback(
    async (text: string, source: 'voice' | 'typed') => {
      tts.cancel()
      emptyStreak.current = source === 'voice' && !text.trim() ? emptyStreak.current + 1 : 0
      if (text.trim()) say('you', text.trim())
      if (text.trim() && !invoice?.pending) {
        const answer = await askOnly(text.trim())
        if (answer) {
          say('agent', answer)
          tts.speak(answer, language === 'auto' ? 'en' : language)
          return
        }
      }
      const reply = await billing.send(text, source)
      if (!reply) return
      if (reply.speak) say('agent', reply.speak)
      if (reply.status === 'saved' || reply.status === 'deleted' || reply.master_changed) setRefreshKey((k) => k + 1)
      // A bill command from any other screen opens the bill it is building.
      if (!BILLING_ROUTES.includes(route) && reply.invoice.items.length > 0) navigate(reply.invoice.bill_type.startsWith('PURCHASE') ? 'bills' : 'invoices')
      // After a question, listen again hands-free (but not forever if the shop is just noisy).
      const askedBack = reply.status === 'clarify' || reply.status === 'confirm'
      const relisten = source === 'voice' && askedBack && emptyStreak.current < 2 && recognition.supported
      tts.speak(reply.speak, reply.lang, relisten ? () => recognition.start(RECOGNITION_LANG[language]) : undefined)
    },
    [askOnly, billing, invoice, language, navigate, recognition, route, say, tts],
  )

  useEffect(() => {
    handleSpeechRef.current = (text) => void run(text, 'voice')
  }, [run])

  const onSaveItem = useCallback(
    async (itemId: string | null, body: ItemInput) => {
      tts.cancel()
      const { product_id, ...changes } = body
      const reply = itemId ? await billing.editItem(itemId, changes) : await billing.addItem({ product_id, ...changes })
      if (reply) tts.speak(reply.speak, reply.lang)
      return reply
    },
    [billing, tts],
  )
  const onRemoveItem = useCallback(
    async (itemId: string) => {
      const reply = await billing.removeItem(itemId)
      if (reply) tts.speak(reply.speak, reply.lang)
    },
    [billing, tts],
  )

  const onMic = () => (recognition.listening ? recognition.stop() : startListening())
  const onCommand = (text: string) => void run(text, 'typed')
  const changed = () => setRefreshKey((k) => k + 1)
  const onDashboardAsk = async (text: string) =>
    (await askOnly(text)) ?? 'I can answer questions about dues, sales and purchases. To create or change a bill, use the assistant button.'

  const billingView = (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-2xl font-bold tracking-tight">{route === 'bills' ? 'Bills' : 'Invoices'}</h2>
        {invoice && (
          <ToggleGroup
            type="single"
            value={invoice.bill_type.startsWith('SALES') ? 'SALES' : 'PURCHASE'}
            onValueChange={(v) => {
              if (!v || v === invoice.bill_type) return
              void billing.patch({ bill_type: v as 'SALES' | 'PURCHASE' })
              navigate(v === 'PURCHASE' ? 'bills' : 'invoices')
            }}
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
      </div>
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
            locations={locations}
            products={products}
            busy={billing.busy}
            onPatch={(body) => void billing.patch(body)}
            onCommand={onCommand}
            onNew={() => void billing.startNew()}
            onSaveItem={onSaveItem}
            onRemoveItem={(id) => void onRemoveItem(id)}
            onMasterAdded={changed}
          />
        </div>
      )}
    </div>
  )

  return (
    <AppShell
      route={route}
      onNavigate={navigate}
      firmName={firmName}
      onAsk={(t) => {
        setAssistantOpen(true)
        void run(t, 'typed')
      }}
      top={
        <Select value={language} onValueChange={(v) => setLanguage(v as Lang)}>
          <SelectTrigger className="h-10 w-32 sm:w-36" aria-label="Spoken language">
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
      }
    >
      {route === 'dashboard' && <Dashboard onNavigate={navigate} onAsk={onDashboardAsk} refreshKey={refreshKey} />}
      {BILLING_ROUTES.includes(route) && billingView}
      {route === 'customers' && <MastersTab key="c" title="Customers" kinds={['customers']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'suppliers' && <MastersTab key="s" title="Suppliers" kinds={['suppliers']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'items' && (
        <div className="space-y-6">
          <MastersTab key="p" title="Items" kinds={['products']} refreshKey={refreshKey} onChanged={changed} />
          <CatalogTab refreshKey={refreshKey} locations={locations} />
        </div>
      )}
      {route === 'ledgers' && <MastersTab key="l" title="Ledgers" kinds={['ledgers']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'groups' && <MastersTab key="g" title="Account groups" kinds={['groups']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'setup' && <MastersTab key="u" title="Item setup" kinds={['locations', 'categories', 'units']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'saved' && (
        <BillsTab
          refreshKey={refreshKey}
          onReturn={(inv) => {
            billing.adopt(inv)
            navigate(inv.bill_type.startsWith('PURCHASE') ? 'bills' : 'invoices')
          }}
        />
      )}
      {route === 'settings' && <SettingsPage onSaved={changed} />}

      <Assistant
        open={assistantOpen}
        onOpenChange={setAssistantOpen}
        lines={chat}
        busy={billing.busy}
        listening={recognition.listening}
        interim={recognition.interim}
        micSupported={recognition.supported}
        speakEnabled={tts.enabled}
        onToggleSpeak={() => tts.setEnabled(!tts.enabled)}
        onMic={onMic}
        onSend={(t) => void run(t, 'typed')}
      />
    </AppShell>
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
