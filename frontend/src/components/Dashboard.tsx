import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import { ArrowRight, Check, Loader2, Send } from 'lucide-react'
import { ErrorState } from '@/components/ErrorState'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { api, type Analytics, type DashCard, type Dashboard as DashData, type Granularity, type VoiceMetrics } from '@/lib/api'
import type { ReportFilter } from '@/lib/agentTypes'
import type { TrendSeries } from '@/components/dashboard/AnalyticsCharts'
import { useAuth } from '@/lib/auth'
import { money, moneyShort } from '@/lib/format'
import { NAV, type RouteId } from '@/lib/routes'

// Set to true to show the trend charts again (they are switched off for now).
const SHOW_CHARTS = false

const Charts = {
  Trend: lazy(() => import('@/components/dashboard/AnalyticsCharts').then((m) => ({ default: m.TrendChart }))),
  Mix: lazy(() => import('@/components/dashboard/AnalyticsCharts').then((m) => ({ default: m.MixChart }))),
  Rank: lazy(() => import('@/components/dashboard/AnalyticsCharts').then((m) => ({ default: m.RankChart }))),
  Aging: lazy(() => import('@/components/dashboard/AnalyticsCharts').then((m) => ({ default: m.AgingChart }))),
  Cash: lazy(() => import('@/components/dashboard/AnalyticsCharts').then((m) => ({ default: m.CashChart }))),
}
const PERIODS = [
  { id: '7', label: '7 days', days: 7, g: 'day' },
  { id: '30', label: '30 days', days: 30, g: 'day' },
  { id: '90', label: '90 days', days: 90, g: 'week' },
  { id: 'fy', label: 'This year', days: 0, g: 'month' },
] as const
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
function rangeFor(id: (typeof PERIODS)[number]['id']): { from: string; to: string } {
  const now = new Date()
  if (id === 'fy') return { from: iso(new Date(now.getMonth() >= 3 ? now.getFullYear() : now.getFullYear() - 1, 3, 1)), to: iso(now) }
  const days = PERIODS.find((p) => p.id === id)!.days
  return { from: iso(new Date(now.getFullYear(), now.getMonth(), now.getDate() - days + 1)), to: iso(now) }
}

const QUESTIONS = ['Who owes us the most money?', "How much were today's sales?", "How much did we purchase this month?"]
const TILES: Record<'Sales' | 'Purchases', RouteId[]> = {
  Sales: ['customers', 'invoices', 'saved'],
  Purchases: ['suppliers', 'bills', 'items'],
}

function Change({ card }: { card: DashCard }) {
  if (card.change_pct === null) return <span>{card.month === 0 ? 'No change' : 'New this month'}</span>
  const up = card.change_pct >= 0
  return <span className={up ? 'text-emerald-500' : 'text-red-500'}>{`${up ? '+' : ''}${card.change_pct.toFixed(0)}% vs last month`}</span>
}

function VoiceStats({ m }: { m: VoiceMetrics }) {
  const mins = m.median_seconds_per_bill
  const time = mins === null ? '-' : mins < 60 ? `${mins}s` : `${Math.floor(mins / 60)}m ${String(mins % 60).padStart(2, '0')}s`
  const pct = (v: number | null) => (v === null ? '-' : `${Math.round(v)}%`)
  const stats = [
    { label: 'Time per bill', value: time, hint: `Median, first command to saved, over ${m.bills_timed} bill${m.bills_timed === 1 ? '' : 's'}` },
    { label: 'Understood', value: pct(m.understood_pct), hint: `Of ${m.commands} commands, did something useful` },
    { label: 'Spoken', value: pct(m.voice_pct), hint: 'Commands given by voice rather than typed' },
    { label: 'Handled by rules', value: pct(m.rules_pct), hint: 'Instant and free; the rest needed the LLM or failed' },
  ]
  return (
    <section>
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-widest text-muted-foreground">Voice billing, last {m.days} days</h3>
      <div className="grid grid-cols-2 divide-x divide-y rounded-2xl border bg-card lg:grid-cols-4 lg:divide-y-0">
        {stats.map((s) => (
          <div key={s.label} className="p-4" title={s.hint}>
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{s.label}</p>
            <p className="mt-1 text-2xl font-semibold tabular-nums">{s.value}</p>
            <p className="mt-1 text-xs text-muted-foreground">{s.hint}</p>
          </div>
        ))}
      </div>
    </section>
  )
}

function Kpi({ label, card, hint, on, onToggle }: { label: string; card: DashCard; hint: string; on?: boolean; onToggle?: () => void }) {
  return (
    <div
      className={`p-4 ${onToggle ? 'cursor-pointer transition hover:bg-accent/40' : ''} ${on === false ? 'opacity-50' : ''}`}
      onClick={onToggle}
      role={onToggle ? 'button' : undefined}
      aria-pressed={onToggle ? on : undefined}
      tabIndex={onToggle ? 0 : undefined}
      onKeyDown={(e) => { if (onToggle && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); onToggle() } }}
    >
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground" title={hint}>{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{money(card.month)}</p>
      <p className="mt-1 flex flex-wrap gap-x-3 text-xs text-muted-foreground">
        <span>YTD {moneyShort(card.year)}</span>
        <Change card={card} />
      </p>
    </div>
  )
}

export function Dashboard({ onNavigate, onAsk, refreshKey, onOpenReport }: { onNavigate: (r: RouteId) => void; onAsk: (text: string) => Promise<string>; refreshKey: number; onOpenReport: (f: ReportFilter) => void }) {
  const { user } = useAuth()
  const [data, setData] = useState<DashData | null>(null)
  const [error, setError] = useState('')
  const [q, setQ] = useState('')
  const [answer, setAnswer] = useState('')
  const [asking, setAsking] = useState(false)
  const [voice, setVoice] = useState<VoiceMetrics | null>(null)
  const [period, setPeriod] = useState<(typeof PERIODS)[number]['id']>('30')
  const [analytics, setAnalytics] = useState<Analytics | null>(null)
  const [chartError, setChartError] = useState(false)
  const [series, setSeries] = useState<TrendSeries[]>(['sales', 'purchases'])
  const g: Granularity = PERIODS.find((p) => p.id === period)!.g

  const load = useCallback(async () => {
    try {
      setData(await api.dashboard())
      setError('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    }
  }, [])
  useEffect(() => {
    void load()
    api.voiceMetrics().then(setVoice).catch(() => setVoice(null))
  }, [load, refreshKey])

  useEffect(() => {
    if (!SHOW_CHARTS) return
    let live = true
    setChartError(false)
    api.analytics({ ...rangeFor(period), granularity: g })
      .then((a) => live && setAnalytics(a))
      .catch(() => live && setChartError(true))
    return () => { live = false }
  }, [period, g, refreshKey])

  const toggle = (k: TrendSeries) => setSeries((s) => (s.includes(k) ? (s.length > 1 ? s.filter((x) => x !== k) : s) : [...s, k]))
  const openDay = (bucket: string) => {
    const end = g === 'day' ? bucket : g === 'week' ? iso(new Date(new Date(bucket + 'T00:00:00').getTime() + 6 * 864e5)) : iso(new Date(new Date(bucket + 'T00:00:00').getFullYear(), new Date(bucket + 'T00:00:00').getMonth() + 1, 0))
    onOpenReport({ kind: 'sales', period: 'custom', from: bucket, to: end })
  }

  const ask = async (text: string) => {
    if (!text.trim()) return
    setQ(text)
    setAsking(true)
    setAnswer(await onAsk(text.trim()))
    setAsking(false)
  }

  if (error) return <ErrorState title="Could not load your dashboard" message={error} onRetry={load} />
  if (!data) return <div className="space-y-4"><Skeleton className="h-16" /><Skeleton className="h-52" /><Skeleton className="h-28" /></div>

  const pending = data.checklist.filter((c) => !c.done)
  const first = (user?.name || user?.email || '').split(/[\s@]/)[0]
  const label = (id: RouteId) => NAV.flatMap((g) => g.items).find((i) => i.id === id)!
  const fmt = (iso: string) => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })

  return (
    <div className="fade-up space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Welcome back, {first}</h2>
        <p className="text-muted-foreground">{data.firm_name}</p>
      </div>

      {pending.length > 0 && (
        <section className="rounded-2xl border bg-card p-2">
          <h3 className="px-4 pb-1 pt-3 text-xs font-semibold uppercase tracking-widest text-muted-foreground">Finish setting up</h3>
          <ul>
            {data.checklist.map((c) => (
              <li key={c.key} className="flex items-center gap-3 rounded-xl px-4 py-3">
                <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border ${c.done ? 'border-primary bg-primary text-primary-foreground' : 'border-dashed'}`}>
                  {c.done && <Check className="h-3 w-3" />}
                </span>
                <div className="min-w-0 flex-1">
                  <p className={`font-medium ${c.done ? 'text-muted-foreground line-through' : ''}`}>{c.title}</p>
                  <p className="text-sm text-muted-foreground">{c.hint}</p>
                </div>
                {!c.done && (
                  <Button variant="outline" onClick={() => onNavigate(c.route as RouteId)} className="shrink-0">
                    {c.action} <ArrowRight />
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <div className="grid grid-cols-2 divide-x divide-y rounded-2xl border bg-card lg:grid-cols-4 lg:divide-y-0">
          <Kpi label="Revenue" card={data.revenue} hint="Sales minus sales returns." on={SHOW_CHARTS ? series.includes('sales') : undefined} onToggle={SHOW_CHARTS ? () => toggle('sales') : undefined} />
          <Kpi label="Purchases" card={data.purchases} hint="Purchases minus purchase returns." on={SHOW_CHARTS ? series.includes('purchases') : undefined} onToggle={SHOW_CHARTS ? () => toggle('purchases') : undefined} />
          <Kpi label="Net" card={data.net} hint="Sales minus purchases." on={SHOW_CHARTS ? series.includes('net') : undefined} onToggle={SHOW_CHARTS ? () => toggle('net') : undefined} />
          <div className="p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">New customers</p>
            <p className="mt-1 text-2xl font-semibold tabular-nums">{data.new_customers.month}</p>
            <p className="mt-1 flex flex-wrap gap-x-3 text-xs text-muted-foreground">
              <span>YTD {data.new_customers.year}</span>
              <span>{data.new_customers.change === 0 ? 'Same as last month' : `${data.new_customers.change > 0 ? '+' : ''}${data.new_customers.change} vs last month`}</span>
            </p>
          </div>
        </div>
        <p className="mt-2 text-xs text-muted-foreground">
          Saved bills only. Month to date {fmt(data.period.from)} to {fmt(data.period.to)}, against the same days of last month ({fmt(data.period.compare_from)} to {fmt(data.period.compare_to)}). Year to date from {fmt(data.period.fy_from)}.
        </p>
      </section>

      {SHOW_CHARTS && <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">Trends</h3>
          <div role="group" aria-label="Period" className="flex rounded-xl border bg-card p-0.5">
            {PERIODS.map((p) => (
              <button key={p.id} type="button" aria-pressed={period === p.id} onClick={() => setPeriod(p.id)}
                className={`rounded-[10px] px-3 py-1.5 text-sm transition ${period === p.id ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:text-foreground'}`}>
                {p.label}
              </button>
            ))}
          </div>
        </div>
        {chartError ? (
          <p className="rounded-2xl border bg-card p-6 text-sm text-muted-foreground">Charts could not load. Your numbers above are fine.</p>
        ) : !analytics ? (
          <div className="grid gap-4 lg:grid-cols-3"><Skeleton className="h-80 lg:col-span-2" /><Skeleton className="h-80" /></div>
        ) : (
          <Suspense fallback={<Skeleton className="h-80" />}>
            <div className="grid gap-4 lg:grid-cols-3">
              <Charts.Trend data={analytics} g={g} series={series} onPoint={openDay} />
              <Charts.Mix mix={analytics.payment_mix} />
              <Charts.Rank title="Top items" rows={analytics.top_items} color="var(--chart-1)" onPick={() => onNavigate('items')} />
              <Charts.Rank title="Top customers" rows={analytics.top_customers} color="var(--chart-4)" onPick={() => onNavigate('customers')} />
              <Charts.Aging aging={analytics.aging} />
              <Charts.Cash data={analytics.cash_flow} g={g} />
              <section className="rounded-2xl border bg-card p-4">
                <h3 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">Running low</h3>
                {analytics.low_stock.length === 0 ? (
                  <p className="py-8 text-center text-sm text-muted-foreground">Everything is above its reorder level.</p>
                ) : (
                  <ul className="mt-2 divide-y">
                    {analytics.low_stock.map((p) => (
                      <li key={p.name}>
                        <button type="button" onClick={() => onNavigate('items')} className="flex w-full justify-between py-2 text-left text-sm hover:text-primary">
                          <span>{p.name}</span>
                          <span className="font-medium tabular-nums text-destructive">{p.stock} {p.unit}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          </Suspense>
        )}
      </section>}

      {voice && voice.commands > 0 && <VoiceStats m={voice} />}

      <section className="grid gap-4 rounded-2xl border bg-gradient-to-br from-card to-primary/15 p-5 lg:grid-cols-2">
        <div>
          <h3 className="text-xl font-bold">Ask anything</h3>
          <p className="text-sm text-muted-foreground">Answered from your saved bills and masters.</p>
          <div className="mt-4 flex flex-wrap gap-2">
            {QUESTIONS.map((t) => (
              <button key={t} type="button" onClick={() => void ask(t)} className="rounded-full border bg-secondary px-3 py-1.5 text-sm hover:bg-accent">
                {t}
              </button>
            ))}
          </div>
        </div>
        <div className="space-y-3">
          <form onSubmit={(e) => { e.preventDefault(); void ask(q) }} className="flex items-center gap-2 rounded-xl border bg-background p-2">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Ask a question about this business"
              className="h-10 min-w-0 flex-1 bg-transparent px-2 text-sm focus-visible:outline-none"
              aria-label="Ask a question"
            />
            <Button type="submit" size="icon" disabled={asking || !q.trim()} aria-label="Ask">
              {asking ? <Loader2 className="animate-spin" /> : <Send />}
            </Button>
          </form>
          {answer && <p role="status" className="rounded-xl bg-background/70 p-3 text-sm">{answer}</p>}
        </div>
      </section>

      {data.top_debtors.length > 0 && (
        <section className="rounded-2xl border bg-card p-4">
          <h3 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">Who owes you</h3>
          <ul className="mt-2 divide-y">
            {data.top_debtors.map((d) => (
              <li key={d.name} className="flex justify-between py-2 text-sm">
                <span>{d.name}</span>
                <span className="font-medium tabular-nums">{money(d.amount)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {(['Sales', 'Purchases'] as const).map((group) => (
          <section key={group} className="rounded-2xl border bg-card p-4">
            <h3 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">{group}</h3>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {TILES[group].map((id) => {
                const item = label(id)
                return (
                  <button key={id} type="button" onClick={() => onNavigate(id)} className="flex items-start gap-3 rounded-xl border border-transparent p-3 text-left transition hover:border-border hover:bg-accent/40">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-secondary"><item.icon className="h-4 w-4" /></span>
                    <span>
                      <span className="block font-medium">{item.label}</span>
                      <span className="block text-sm text-muted-foreground">{item.hint}</span>
                    </span>
                  </button>
                )
              })}
            </div>
          </section>
        ))}
      </div>
    </div>
  )
}
