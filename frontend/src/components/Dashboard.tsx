import { useEffect, useState } from 'react'
import { ArrowRight, Check, Loader2, Send } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { api, type DashCard, type Dashboard as DashData } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { money, moneyShort } from '@/lib/format'
import { NAV, type RouteId } from '@/lib/routes'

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

function Kpi({ label, card, hint }: { label: string; card: DashCard; hint: string }) {
  return (
    <div className="p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground" title={hint}>{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{money(card.month)}</p>
      <p className="mt-1 flex flex-wrap gap-x-3 text-xs text-muted-foreground">
        <span>YTD {moneyShort(card.year)}</span>
        <Change card={card} />
      </p>
    </div>
  )
}

export function Dashboard({ onNavigate, onAsk, refreshKey }: { onNavigate: (r: RouteId) => void; onAsk: (text: string) => Promise<string>; refreshKey: number }) {
  const { user } = useAuth()
  const [data, setData] = useState<DashData | null>(null)
  const [error, setError] = useState('')
  const [q, setQ] = useState('')
  const [answer, setAnswer] = useState('')
  const [asking, setAsking] = useState(false)

  useEffect(() => {
    api.dashboard().then(setData).catch((e: Error) => setError(e.message))
  }, [refreshKey])

  const ask = async (text: string) => {
    if (!text.trim()) return
    setQ(text)
    setAsking(true)
    setAnswer(await onAsk(text.trim()))
    setAsking(false)
  }

  if (error) return <p role="alert" className="text-destructive">{error}</p>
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
          <Kpi label="Revenue" card={data.revenue} hint="Sales minus sales returns" />
          <Kpi label="Purchases" card={data.purchases} hint="Purchases minus purchase returns" />
          <Kpi label="Net" card={data.net} hint="Sales minus purchases, until accounts are posted to ledgers" />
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
