import { useMemo, useState } from 'react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, XAxis, YAxis } from 'recharts'
import { ChartContainer, ChartLegend, ChartLegendContent, ChartTooltip, ChartTooltipContent, type ChartConfig } from '@/components/ui/chart'
import type { Analytics, Granularity } from '@/lib/api'
import { money } from '@/lib/format'

const short = (n: number) => (n >= 1e7 ? `₹${(n / 1e7).toFixed(1)}Cr` : n >= 1e5 ? `₹${(n / 1e5).toFixed(1)}L` : n >= 1e3 ? `₹${(n / 1e3).toFixed(0)}k` : `₹${n}`)
const label = (iso: string, g: Granularity) =>
  new Date(iso + 'T00:00:00').toLocaleDateString('en-IN', g === 'month' ? { month: 'short', year: '2-digit' } : { day: 'numeric', month: 'short' })

const trendConfig = {
  sales: { label: 'Sales', color: 'var(--chart-1)' },
  purchases: { label: 'Purchases', color: 'var(--chart-2)' },
  net: { label: 'Net', color: 'var(--chart-3)' },
} satisfies ChartConfig

function Card({ title, hint, children, className = '' }: { title: string; hint?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border bg-card p-4 ${className}`}>
      <h3 className="flex items-baseline justify-between text-xs font-semibold uppercase tracking-widest text-muted-foreground">
        {title}
        {hint && <span className="text-[11px] font-normal normal-case tracking-normal">{hint}</span>}
      </h3>
      <div className="mt-3">{children}</div>
    </section>
  )
}
const Empty = () => <p className="py-10 text-center text-sm text-muted-foreground">No data for this period.</p>

export type TrendSeries = keyof typeof trendConfig

export function TrendChart({ data, g, series, onPoint }: { data: Analytics; g: Granularity; series: TrendSeries[]; onPoint: (bucket: string) => void }) {
  const rows = data.trend.map((r) => ({ ...r, label: label(r.bucket, g) }))
  return (
    <Card title="Sales vs purchases" hint="Click a point to open the report" className="lg:col-span-2">
      {rows.length === 0 ? <Empty /> : (
        <ChartContainer config={trendConfig} className="h-64 w-full">
          <AreaChart data={rows} onClick={(e) => { const i = Number(e?.activeTooltipIndex); if (rows[i]) onPoint(rows[i].bucket) }} className="cursor-pointer">
            <CartesianGrid vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} minTickGap={24} />
            <YAxis tickFormatter={short} tickLine={false} axisLine={false} width={52} />
            <ChartTooltip content={<ChartTooltipContent valueFormatter={(v) => money(Number(v))} />} />
            <ChartLegend content={<ChartLegendContent />} />
            {series.map((k) => (
              <Area key={k} dataKey={k} type="monotone" stroke={`var(--color-${k})`} fill={`var(--color-${k})`} fillOpacity={k === 'sales' ? 0.18 : 0.06} strokeWidth={2} />
            ))}
          </AreaChart>
        </ChartContainer>
      )}
    </Card>
  )
}

export function MixChart({ mix }: { mix: Analytics['payment_mix'] }) {
  const parts = [
    { key: 'cash', name: 'Cash', value: mix.cash, fill: 'var(--chart-3)' },
    { key: 'bank', name: 'Bank / UPI', value: mix.bank, fill: 'var(--chart-2)' },
    { key: 'credit', name: 'On credit', value: mix.credit, fill: 'var(--chart-1)' },
  ]
  const total = parts.reduce((a, p) => a + p.value, 0)
  const config = Object.fromEntries(parts.map((p) => [p.key, { label: p.name, color: p.fill }])) as ChartConfig
  return (
    <Card title="How customers pay">
      {total === 0 ? <Empty /> : (
        <>
          <ChartContainer config={config} className="mx-auto h-48 w-full">
            <PieChart>
              <ChartTooltip content={<ChartTooltipContent hideLabel nameKey="key" valueFormatter={(v) => money(Number(v))} />} />
              <Pie data={parts} dataKey="value" nameKey="key" innerRadius={52} outerRadius={78} paddingAngle={2} strokeWidth={0}>
                {parts.map((p) => <Cell key={p.key} fill={p.fill} />)}
              </Pie>
            </PieChart>
          </ChartContainer>
          <ul className="mt-2 space-y-1 text-sm">
            {parts.map((p) => (
              <li key={p.key} className="flex items-center justify-between">
                <span className="flex items-center gap-2"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: p.fill }} />{p.name}</span>
                <span className="tabular-nums text-muted-foreground">{Math.round((p.value / total) * 100)}%</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Card>
  )
}

/** Horizontal bars; clicking one runs onPick(name). */
export function RankChart({ title, rows, color, onPick }: { title: string; rows: { name: string; amount: number }[]; color: string; onPick?: (name: string) => void }) {
  const config = { amount: { label: 'Sales', color } } satisfies ChartConfig
  const [hover, setHover] = useState<number | null>(null)
  const data = useMemo(() => rows.slice(0, 6), [rows])
  return (
    <Card title={title}>
      {data.length === 0 ? <Empty /> : (
        <ChartContainer config={config} className="h-60 w-full">
          <BarChart data={data} layout="vertical" margin={{ left: 0, right: 8 }}>
            <XAxis type="number" hide />
            <YAxis type="category" dataKey="name" width={96} tickLine={false} axisLine={false} tickFormatter={(v: string) => (v.length > 14 ? v.slice(0, 13) + '…' : v)} />
            <ChartTooltip cursor={false} content={<ChartTooltipContent hideLabel valueFormatter={(v) => money(Number(v))} />} />
            <Bar dataKey="amount" radius={6} className={onPick ? 'cursor-pointer' : ''} onClick={(d) => onPick?.(String((d as { name?: string }).name ?? ''))} onMouseLeave={() => setHover(null)}>
              {data.map((_, i) => <Cell key={i} fill="var(--color-amount)" fillOpacity={hover === null || hover === i ? 1 : 0.45} onMouseEnter={() => setHover(i)} />)}
            </Bar>
          </BarChart>
        </ChartContainer>
      )}
    </Card>
  )
}

export function AgingChart({ aging }: { aging: Analytics['aging'] }) {
  const config = { amount: { label: 'Owed', color: 'var(--chart-1)' } } satisfies ChartConfig
  const fills = ['var(--chart-3)', 'var(--chart-2)', 'var(--chart-4)', 'var(--chart-1)']
  const empty = aging.every((a) => a.amount === 0)
  return (
    <Card title="Receivables by age" hint="days overdue">
      {empty ? <Empty /> : (
        <ChartContainer config={config} className="h-60 w-full">
          <BarChart data={aging}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} />
            <YAxis tickFormatter={short} tickLine={false} axisLine={false} width={52} />
            <ChartTooltip cursor={false} content={<ChartTooltipContent hideLabel valueFormatter={(v) => money(Number(v))} />} />
            <Bar dataKey="amount" radius={[6, 6, 0, 0]}>{aging.map((_, i) => <Cell key={i} fill={fills[i]} />)}</Bar>
          </BarChart>
        </ChartContainer>
      )}
    </Card>
  )
}

const cashConfig = {
  received: { label: 'Received', color: 'var(--chart-3)' },
  paid: { label: 'Paid out', color: 'var(--chart-1)' },
} satisfies ChartConfig

export function CashChart({ data, g }: { data: Analytics['cash_flow']; g: Granularity }) {
  const rows = data.map((r) => ({ ...r, label: label(r.bucket, g) }))
  return (
    <Card title="Money in vs out" hint="Receipts recorded outside bills" className="lg:col-span-2">
      {rows.length === 0 ? <Empty /> : (
        <ChartContainer config={cashConfig} className="h-52 w-full">
          <BarChart data={rows}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} minTickGap={24} />
            <YAxis tickFormatter={short} tickLine={false} axisLine={false} width={52} />
            <ChartTooltip content={<ChartTooltipContent valueFormatter={(v) => money(Number(v))} />} />
            <ChartLegend content={<ChartLegendContent />} />
            <Bar dataKey="received" fill="var(--color-received)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="paid" fill="var(--color-paid)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ChartContainer>
      )}
    </Card>
  )
}
