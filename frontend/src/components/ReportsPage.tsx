import { useEffect, useMemo, useState } from 'react'
import { AlertCircle, BarChart3, IndianRupee, ReceiptText, Undo2 } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { api, ApiError } from '@/lib/api'
import type { ReportFilter, ReportPeriod, ReportSummary } from '@/lib/agentTypes'
import { money } from '@/lib/format'

const PERIODS: { value: ReportPeriod; label: string }[] = [
  { value: 'today', label: 'Today' },
  { value: 'this_month', label: 'This month' },
  { value: 'last_month', label: 'Last month' },
  { value: 'this_fy', label: 'This financial year' },
  { value: 'custom', label: 'Custom dates' },
]

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

/** Date range for a period, in local time. The Indian financial year starts on 1 April. */
export function rangeOf(period: ReportPeriod, from?: string | null, to?: string | null): { from: string; to: string } {
  const now = new Date()
  switch (period) {
    case 'today':
      return { from: iso(now), to: iso(now) }
    case 'last_month':
      return { from: iso(new Date(now.getFullYear(), now.getMonth() - 1, 1)), to: iso(new Date(now.getFullYear(), now.getMonth(), 0)) }
    case 'this_fy': {
      const y = now.getMonth() >= 3 ? now.getFullYear() : now.getFullYear() - 1
      return { from: iso(new Date(y, 3, 1)), to: iso(now) }
    }
    case 'custom':
      return { from: from || iso(new Date(now.getFullYear(), now.getMonth(), 1)), to: to || iso(now) }
    default:
      return { from: iso(new Date(now.getFullYear(), now.getMonth(), 1)), to: iso(now) }
  }
}

const fmtDate = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })

export function ReportsPage({ filter, onOpenBill }: { filter: ReportFilter | null; onOpenBill: (id: string) => void }) {
  const [kind, setKind] = useState<ReportFilter['kind']>(filter?.kind ?? 'sales')
  const [period, setPeriod] = useState<ReportPeriod>(filter?.period ?? 'this_month')
  const [custom, setCustom] = useState(() => rangeOf('custom', filter?.from, filter?.to))
  const [data, setData] = useState<ReportSummary | null>(null)
  const [error, setError] = useState('')

  // The agent can open this page with a filter; apply it whenever it changes.
  useEffect(() => {
    if (!filter) return
    setKind(filter.kind)
    setPeriod(filter.period)
    if (filter.period === 'custom') setCustom(rangeOf('custom', filter.from, filter.to))
  }, [filter])

  const range = useMemo(() => (period === 'custom' ? custom : rangeOf(period)), [period, custom])

  useEffect(() => {
    let alive = true
    setData(null)
    setError('')
    api
      .reportSummary({ kind, ...range })
      .then((d) => alive && setData(d))
      .catch((e: unknown) => alive && setError(e instanceof ApiError ? e.message : 'Could not load the report.'))
    return () => {
      alive = false
    }
  }, [kind, range])

  const peak = data ? Math.max(1, ...data.days.map((d) => Math.abs(d.total))) : 1
  const label = kind === 'sales' ? 'Sales' : 'Purchases'

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-2xl font-bold tracking-tight">
          <BarChart3 className="h-6 w-6 text-primary" /> Reports
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <ToggleGroup type="single" value={kind} onValueChange={(v) => v && setKind(v as ReportFilter['kind'])} variant="outline" aria-label="Report type" data-agent-target="report-kind">
            <ToggleGroupItem value="sales" className="h-10 px-4 data-[state=on]:bg-primary data-[state=on]:text-primary-foreground">
              Sales
            </ToggleGroupItem>
            <ToggleGroupItem value="purchase" className="h-10 px-4 data-[state=on]:bg-primary data-[state=on]:text-primary-foreground">
              Purchase
            </ToggleGroupItem>
          </ToggleGroup>
          <Select value={period} onValueChange={(v) => setPeriod(v as ReportPeriod)}>
            <SelectTrigger className="h-10 w-48" aria-label="Period" data-agent-target="report-period" data-agent-value={period}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PERIODS.map((p) => (
                <SelectItem key={p.value} value={p.value}>
                  {p.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {period === 'custom' && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <label className="flex items-center gap-2">
            From
            <input type="date" value={custom.from} max={custom.to} onChange={(e) => e.target.value && setCustom((c) => ({ ...c, from: e.target.value }))} className="h-9 rounded-lg border bg-background px-2" />
          </label>
          <label className="flex items-center gap-2">
            To
            <input type="date" value={custom.to} min={custom.from} onChange={(e) => e.target.value && setCustom((c) => ({ ...c, to: e.target.value }))} className="h-9 rounded-lg border bg-background px-2" />
          </label>
        </div>
      )}

      {error && (
        <Alert variant="destructive">
          <AlertCircle />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {!data && !error && <Skeleton className="h-64 w-full" />}

      {data && (
        <>
          <p className="text-sm text-muted-foreground">
            Saved {kind} bills dated {fmtDate(data.from)} to {fmtDate(data.to)}. Returns are subtracted.
          </p>
          <div className="grid grid-cols-1 divide-y rounded-2xl border bg-card sm:grid-cols-3 sm:divide-x sm:divide-y-0">
            <Stat icon={<IndianRupee className="h-4 w-4" />} label={`Net ${label.toLowerCase()}`} value={money(data.net)} />
            <Stat icon={<ReceiptText className="h-4 w-4" />} label="Bills" value={String(data.bill_count)} hint={`Gross ${money(data.gross)}`} />
            <Stat icon={<Undo2 className="h-4 w-4" />} label="Returns" value={money(data.returns)} hint={`${data.return_count} return${data.return_count === 1 ? '' : 's'}`} />
          </div>

          {data.bills.length === 0 ? (
            <Card>
              <CardContent className="py-12 text-center text-sm text-muted-foreground">No saved {kind} bills in this period.</CardContent>
            </Card>
          ) : (
            <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
              <Card className="soft-shadow rounded-2xl">
                <CardHeader>
                  <CardTitle className="text-base">By day</CardTitle>
                </CardHeader>
                <CardContent className="space-y-1.5">
                  {data.days.map((d) => (
                    <div key={d.date} className="grid grid-cols-[5.5rem_1fr_auto] items-center gap-2 text-sm">
                      <span className="text-muted-foreground">{fmtDate(d.date).slice(0, 6)}</span>
                      <span className="h-2 rounded-full bg-muted">
                        <span className="block h-2 rounded-full bg-primary" style={{ width: `${Math.max(2, (Math.abs(d.total) / peak) * 100)}%` }} />
                      </span>
                      <span className="tabular-nums">{money(d.total)}</span>
                    </div>
                  ))}
                </CardContent>
              </Card>
              <Card className="soft-shadow rounded-2xl py-0">
                <CardContent className="p-0">
                  <Table>
                    <TableHeader className="bg-muted/50">
                      <TableRow>
                        <TableHead>Bill no.</TableHead>
                        <TableHead>Party</TableHead>
                        <TableHead className="hidden sm:table-cell">Date</TableHead>
                        <TableHead className="text-right">Total</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.bills.map((b) => {
                        const ret = b.bill_type.endsWith('_RETURN')
                        return (
                          <TableRow key={b.id} tabIndex={0} className="cursor-pointer hover:bg-accent/50" onClick={() => onOpenBill(b.id)} onKeyDown={(e) => e.key === 'Enter' && onOpenBill(b.id)}>
                            <TableCell className="font-mono text-xs">
                              {b.bill_number}
                              {ret && <span className="ml-1 text-amber-600">(return)</span>}
                            </TableCell>
                            <TableCell>{b.party_name ?? 'Walk-in'}</TableCell>
                            <TableCell className="hidden text-muted-foreground sm:table-cell">{fmtDate(b.bill_date)}</TableCell>
                            <TableCell className="text-right tabular-nums">{ret ? `−${money(b.grand_total)}` : money(b.grand_total)}</TableCell>
                          </TableRow>
                        )
                      })}
                    </TableBody>
                  </Table>
                </CardContent>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  )
}

function Stat({ icon, label, value, hint }: { icon: React.ReactNode; label: string; value: string; hint?: string }) {
  return (
    <div className="p-4">
      <p className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {icon}
        {label}
      </p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
    </div>
  )
}
