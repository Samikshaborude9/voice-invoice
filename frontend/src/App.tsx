import { useCallback, useEffect, useRef, useState } from 'react'
import { CheckCircle2, FilePlus2 } from 'lucide-react'
import { toast } from 'sonner'
import { BillsTab } from '@/components/BillsTab'
import { CatalogTab } from '@/components/CatalogTab'
import { Dashboard } from '@/components/Dashboard'
import { InvoicePreview } from '@/components/InvoicePreview'
import { MastersTab } from '@/components/MastersTab'
import { ReceiptsPage } from '@/components/ReceiptsPage'
import { ReportsPage } from '@/components/ReportsPage'
import { AgentDock } from '@/components/agent/AgentDock'
import { AgentPage } from '@/components/agent/AgentPage'
import { SmartPointer } from '@/components/agent/SmartPointer'
import { useConfirm } from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { SettingsPage } from '@/components/SettingsPage'
import { VoicePanel } from '@/components/VoicePanel'
import { Assistant, type ChatLine } from '@/components/shell/Assistant'
import { AppShell } from '@/components/shell/AppShell'
import { Skeleton } from '@/components/ui/skeleton'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { useAgent } from '@/hooks/useAgent'
import { useBilling } from '@/hooks/useBilling'
import { RECOGNITION_LANG, useSpeechRecognition } from '@/hooks/useSpeechRecognition'
import { useSpeechSynthesis } from '@/hooks/useSpeechSynthesis'
import type { AgentContext } from '@/agent/registry'
import { useGuidance } from '@/agent/useGuidance'
import type { ReportFilter } from '@/lib/agentTypes'
import { api, ApiError } from '@/lib/api'
import { useRoute, type RouteId } from '@/lib/routes'
import type { ItemInput, Lang, Party, Product, StockLocation } from '@/lib/types'

const LANGUAGES: { value: Lang; label: string }[] = [
  { value: 'auto', label: 'Auto detect' },
  { value: 'en', label: 'English' },
  { value: 'hi', label: 'हिन्दी' },
  { value: 'mr', label: 'मराठी' },
]
const BILLING_ROUTES: RouteId[] = ['invoices', 'bills']
// Said on its own, these end conversation mode ("bas", "ho gaya", "stop", "thamb"...).
// Answers to an AI agent confirmation ("Start a new bill instead?").
const YES_WORDS = /^\s*(yes|yeah|yep|ok(ay)?|sure|go ahead|confirm|do it|haan|haa|ha|ho|hoy|chalega|theek hai|thik hai|हाँ|हां|हो|ठीक है)\b/i
const NO_WORDS = /^\s*(no|nope|cancel|don'?t|nahi|nahin|nako|naka|नहीं|नाही|नको|रद्द)\b/i
const STOP_WORDS = /^\s*(bas|bus|stop|ruko|ruk jao|ho gaya|hogaya|done|that'?s all|band karo|thamb|thamba|zhala|बस|रुको|हो गया|थांब|झालं)\s*[.!]*\s*$/i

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
  // Consecutive commands that went nowhere (silence, "didn't understand", errors): drives the "You can say…" help.
  const [misses, setMisses] = useState(0)
  // Conversation mode: after every reply the mic opens again, so a whole bill is one spoken conversation.
  const [handsFree, setHandsFree] = useState(() => localStorage.getItem('vb.handsfree') === 'on')
  const handsFreeRef = useRef(handsFree)
  // AI agent: the report filter and list search it asked for, and who the mic is listening for.
  const [reportFilter, setReportFilter] = useState<ReportFilter | null>(null)
  const [agentSearch, setAgentSearch] = useState<{ route: string; query: string; n: number }>({ route: '', query: '', n: 0 })
  const [micOwner, setMicOwner] = useState<'agent' | 'billing'>('billing')
  const micOwnerRef = useRef(micOwner)

  const say = useCallback((who: ChatLine['who'], text: string) => {
    setChat((c) => [...c.slice(-40), { id: ++chatId.current, who, text }])
  }, [])

  useEffect(() => {
    localStorage.setItem('vb.lang', language)
  }, [language])
  useEffect(() => {
    handsFreeRef.current = handsFree
    localStorage.setItem('vb.handsfree', handsFree ? 'on' : 'off')
  }, [handsFree])
  // Customers, suppliers and stock locations feed the bill header; reload after any master change.
  // A failure here would silently leave the customer / item pickers empty, so say so and offer a retry.
  useEffect(() => {
    Promise.all([
      api.parties().then(setParties),
      api.locations().then(setLocations),
      api.products().then(setProducts),
      api.firm().then((f) => setFirmName(f.firm_name)),
    ]).then(
      () => toast.dismiss('masters-failed'),
      () =>
        toast.error('Could not load customers and items', {
          id: 'masters-failed',
          description: 'Pickers on the bill may be empty.',
          duration: Infinity,
          action: { label: 'Retry', onClick: () => setRefreshKey((k) => k + 1) },
        }),
    )
  }, [refreshKey])

  const invoice = billing.invoice
  const confirm = useConfirm()

  // The agent's smart pointer. Each walkthrough step after the first is also spoken (the first one
  // follows the agent's own spoken reply), unless the mic is open.
  const guidance = useGuidance({
    route,
    onStep: (step, index) => {
      if (index === 0 || recognition.listening) return
      tts.speak(step.instruction, language !== 'auto' ? language : /[\u0900-\u097F]/.test(step.instruction) ? 'hi' : 'en')
    },
  })

  // Everything the AI agent may do in the UI goes through these existing handlers (see agent/registry.ts).
  const agentCtx: AgentContext = {
    navigate,
    invoice: () => billing.invoice,
    startNewBill: (t) => billing.startNew(t),
    openReport: (f) => {
      setReportFilter({ ...f })
      navigate('reports')
    },
    search: (r, query) => {
      setAgentSearch((s) => ({ route: r, query, n: s.n + 1 }))
      navigate(r)
    },
    point: guidance.showPoint,
    startGuidance: guidance.start,
    stopGuidance: guidance.stop,
  }
  const agent = useAgent({ language, route, invoice, ctx: agentCtx })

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
  const handleSpeechRef = useRef<(text: string, owner: 'agent' | 'billing') => void>(() => undefined)
  const recognition = useSpeechRecognition((text) => handleSpeechRef.current(text, micOwnerRef.current))

  const startListening = useCallback(
    (owner: 'agent' | 'billing' = 'billing') => {
      tts.cancel()
      micOwnerRef.current = owner
      setMicOwner(owner)
      recognition.start(RECOGNITION_LANG[language])
    },
    [language, recognition, tts],
  )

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
      if (source === 'voice' && !text.trim()) setMisses((m) => m + 1)
      const listenAgain = () => startListening('billing')
      // In conversation mode the mic reopens after every reply (but not forever if the shop is just noisy).
      const keepTalking = source === 'voice' && handsFreeRef.current && emptyStreak.current < 2 && recognition.supported
      if (text.trim()) say('you', text.trim())
      if (handsFreeRef.current && STOP_WORDS.test(text)) {
        setHandsFree(false)
        const bye = 'Okay, conversation mode is off. Tap the mic when you need me.'
        say('agent', bye)
        tts.speak(bye, 'en')
        return
      }
      if (text.trim() && !invoice?.pending) {
        const answer = await askOnly(text.trim())
        if (answer) {
          say('agent', answer)
          tts.speak(answer, language === 'auto' ? 'en' : language, keepTalking ? listenAgain : undefined)
          return
        }
      }
      const reply = await billing.send(text, source)
      if (!reply) {
        setMisses((m) => m + 1)
        return
      }
      setMisses((m) => (reply.status === 'unclear' || reply.status === 'error' ? m + 1 : 0))
      // Implicit confirmation for spoken bill changes: say what happened, and make it one tap to take back.
      if (source === 'voice' && reply.status === 'ok' && reply.actions.length > 0 && reply.invoice.status === 'DRAFT' && reply.speak) {
        toast(reply.speak, {
          id: 'voice-action',
          duration: 5000,
          action: { label: 'Undo', onClick: () => void runRef.current('Undo last', 'typed') },
        })
      }
      if (reply.speak) say('agent', reply.speak)
      if (reply.status === 'saved' || reply.status === 'deleted' || reply.master_changed || reply.receipt_changed) setRefreshKey((k) => k + 1)
      // A bill command from any other screen opens the bill it is building.
      if (!BILLING_ROUTES.includes(route) && reply.invoice.items.length > 0) navigate(reply.invoice.bill_type.startsWith('PURCHASE') ? 'bills' : 'invoices')
      // After a question, listen again hands-free even outside conversation mode.
      const askedBack = reply.status === 'clarify' || reply.status === 'confirm'
      const relisten = keepTalking || (source === 'voice' && askedBack && emptyStreak.current < 2 && recognition.supported)
      tts.speak(reply.speak, reply.lang, relisten ? listenAgain : undefined)
    },
    [askOnly, billing, invoice, language, navigate, recognition, route, say, startListening, tts],
  )

  /** One turn with the AI agent: answer a pending confirmation, or send the request, then speak the reply. */
  const runAgent = useCallback(
    async (text: string, source: 'voice' | 'typed') => {
      tts.cancel()
      const clean = text.trim()
      if (!clean) {
        if (source === 'voice') agent.note("I didn't hear anything. Tap the mic and try again, or type your request.", 'agent')
        return
      }
      if (agent.pending && YES_WORDS.test(clean)) return void agent.confirm()
      if (agent.pending && NO_WORDS.test(clean)) return agent.cancel()
      const reply = await agent.send(clean, source)
      if (!reply) return
      const lang = language !== 'auto' ? language : /[\u0900-\u097F]/.test(reply) ? 'hi' : 'en'
      const keepTalking = source === 'voice' && handsFreeRef.current && recognition.supported
      tts.speak(reply, lang, keepTalking ? () => startListening('agent') : undefined)
    },
    [agent, language, recognition.supported, startListening, tts],
  )
  const onAgentMic = () => (recognition.listening ? recognition.stop() : startListening('agent'))
  const agentMicError = micOwner === 'agent' ? recognition.error : null
  const searchFor = (r: string) => (agentSearch.route === r ? agentSearch.query : '')
  const openBill = (id: string) => {
    api
      .getInvoice(id)
      .then((inv) => {
        billing.adopt(inv)
        navigate(inv.bill_type.startsWith('PURCHASE') ? 'bills' : 'invoices')
      })
      .catch((e: unknown) => toast.error(e instanceof ApiError ? e.message : 'Could not open that bill.'))
  }

  // Lets toast actions (which outlive a render) call the latest run().
  const runRef = useRef<typeof run>(async () => undefined)
  useEffect(() => {
    runRef.current = run
    handleSpeechRef.current = (text, owner) => void (owner === 'agent' ? runAgent(text, 'voice') : run(text, 'voice'))
  }, [run, runAgent])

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
  // Removing a line is instant (no "are you sure?"); the toast makes it one tap to bring back.
  const onRemoveItem = useCallback(
    async (itemId: string) => {
      const name = invoice?.items.find((i) => i.id === itemId)?.product_name ?? 'Item'
      const reply = await billing.removeItem(itemId)
      if (!reply) return
      tts.speak(reply.speak, reply.lang)
      toast(`${name} removed`, {
        id: 'item-removed',
        duration: 6000,
        action: { label: 'Undo', onClick: () => void runRef.current('Undo last', 'typed') },
      })
    },
    [billing, invoice, tts],
  )

  // Tapping the mic while the assistant is talking interrupts it and listens straight away (barge-in).
  const onMic = () => (recognition.listening ? recognition.stop() : startListening('billing'))
  const toggleHandsFree = () => {
    const next = !handsFree
    setHandsFree(next)
    if (next && !recognition.listening && BILLING_ROUTES.includes(route)) startListening('billing')
  }
  // Space bar = mic button on the billing screen (not while typing in a field).
  const onMicRef = useRef(onMic)
  useEffect(() => {
    onMicRef.current = onMic
  })
  useEffect(() => {
    if (!BILLING_ROUTES.includes(route)) return
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null
      if (e.code !== 'Space' || e.repeat || el?.closest('input, textarea, select, button, [contenteditable="true"], [role="dialog"]')) return
      e.preventDefault()
      onMicRef.current()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [route])
  const onCommand = (text: string) => void run(text, 'typed')
  /** "New invoice" / "New bill": never drops a draft that has items without asking. */
  const newBill = async () => {
    if (!invoice) return
    const kind = route === 'bills' ? 'PURCHASE' : 'SALES'
    const label = kind === 'PURCHASE' ? 'purchase bill' : 'sales invoice'
    const draft = invoice.status === 'DRAFT'
    if (draft && invoice.items.length === 0 && !invoice.bill_type.endsWith('_RETURN')) {
      toast(`This ${label} is empty and ready. Start by choosing the ${kind === 'PURCHASE' ? 'supplier' : 'customer'}.`, { id: 'new-bill' })
      return
    }
    if (draft && invoice.items.length > 0) {
      const n = invoice.items.length
      const ok = await confirm({
        title: `Start a new ${label}?`,
        description: `The current draft with ${n} item${n === 1 ? '' : 's'} has not been saved and will be set aside.`,
        confirmLabel: `Start new ${label}`,
      })
      if (!ok) return
    }
    await billing.startNew(kind)
  }
  const changed = () => setRefreshKey((k) => k + 1)
  const onDashboardAsk = async (text: string) =>
    (await askOnly(text)) ?? 'I can answer questions about dues, sales and purchases. To create or change a bill, use the assistant button.'

  const billingView = (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-2xl font-bold tracking-tight">{route === 'bills' ? 'Bills' : 'Invoices'}</h2>
        {invoice && (
          <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" className="h-10" disabled={billing.busy} onClick={() => void newBill()} data-agent-target="create-invoice">
            <FilePlus2 /> {route === 'bills' ? 'New bill' : 'New invoice'}
          </Button>
          <ToggleGroup
            data-agent-target="bill-type"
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
          </div>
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
            <div data-agent-target="voice-panel">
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
              handsFree={handsFree}
              onToggleHandsFree={toggleHandsFree}
              onMic={onMic}
              onCommand={onCommand}
              struggling={misses >= 2}
            />
            </div>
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
      {route === 'dashboard' && <Dashboard onNavigate={navigate} onAsk={onDashboardAsk} refreshKey={refreshKey} onOpenReport={agentCtx.openReport} />}
      {BILLING_ROUTES.includes(route) && billingView}
      {route === 'agent' && (
        <AgentPage
          messages={agent.messages}
          status={agent.status}
          activity={agent.activity}
          pending={agent.pending}
          listening={recognition.listening && micOwner === 'agent'}
          interim={micOwner === 'agent' ? recognition.interim : ''}
          micSupported={recognition.supported}
          micError={agentMicError}
          speaking={tts.speaking}
          speakEnabled={tts.enabled}
          languageLabel={LANGUAGES.find((l) => l.value === language)?.label ?? 'Auto detect'}
          onToggleSpeak={() => tts.setEnabled(!tts.enabled)}
          onStopSpeaking={tts.cancel}
          onMic={onAgentMic}
          onSend={(t) => void runAgent(t, 'typed')}
          onConfirm={() => void agent.confirm()}
          onCancel={agent.cancel}
          onClear={() => {
            tts.cancel()
            guidance.stop()
            agent.clear()
          }}
        />
      )}
      {route === 'reports' && <ReportsPage filter={reportFilter} onOpenBill={openBill} />}
      {route === 'customers' && (
        <MastersTab key={`c${agentSearch.n}`} title="Customers" kinds={['customers']} refreshKey={refreshKey} onChanged={changed} query={searchFor('customers')} />
      )}
      {route === 'suppliers' && (
        <MastersTab key={`s${agentSearch.n}`} title="Suppliers" kinds={['suppliers']} refreshKey={refreshKey} onChanged={changed} query={searchFor('suppliers')} />
      )}
      {route === 'items' && (
        <div className="space-y-6">
          <MastersTab key={`p${agentSearch.n}`} title="Items" kinds={['products']} refreshKey={refreshKey} onChanged={changed} query={searchFor('items')} />
          <CatalogTab refreshKey={refreshKey} locations={locations} />
        </div>
      )}
      {route === 'ledgers' && <MastersTab key="l" title="Ledgers" kinds={['ledgers']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'groups' && <MastersTab key="g" title="Account groups" kinds={['groups']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'setup' && <MastersTab key="u" title="Item setup" kinds={['locations', 'categories', 'units']} refreshKey={refreshKey} onChanged={changed} />}
      {route === 'saved' && (
        <BillsTab
          refreshKey={refreshKey}
          query={searchFor('saved')}
          onReturn={(inv) => {
            billing.adopt(inv)
            navigate(inv.bill_type.startsWith('PURCHASE') ? 'bills' : 'invoices')
          }}
        />
      )}
      {route === 'receipts' && <ReceiptsPage refreshKey={refreshKey} onChanged={changed} />}
      {route === 'settings' && <SettingsPage onSaved={changed} />}

      {/* The dock would sit on top of the controls the pointer is showing, so it steps aside during a walkthrough. */}
      {route !== 'agent' && agent.docked && !assistantOpen && !guidance.session && agent.messages.length > 0 && (
        <AgentDock
          messages={agent.messages}
          status={agent.status}
          activity={agent.activity}
          pending={agent.pending}
          listening={recognition.listening && micOwner === 'agent'}
          interim={micOwner === 'agent' ? recognition.interim : ''}
          micSupported={recognition.supported}
          micError={agentMicError}
          speaking={tts.speaking}
          onStopSpeaking={tts.cancel}
          onMic={onAgentMic}
          onSend={(t) => void runAgent(t, 'typed')}
          onConfirm={() => void agent.confirm()}
          onCancel={agent.cancel}
          onOpenPage={() => navigate('agent')}
          onClose={() => agent.setDocked(false)}
        />
      )}
      <SmartPointer g={guidance} route={route} onNavigate={navigate} />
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
