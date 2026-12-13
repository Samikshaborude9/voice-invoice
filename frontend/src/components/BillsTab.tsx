import { useCallback, useEffect, useState } from 'react'
import { IndianRupee, Receipt, Search, Undo2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { date, money, pct, qty } from '@/lib/format'
import type { Invoice, InvoiceSummary } from '@/lib/types'

const TYPE_LABEL = {
  SALES: 'Sales',
  PURCHASE: 'Purchase',
  SALES_RETURN: 'Sales return',
  PURCHASE_RETURN: 'Purchase return',
} as const

export function BillsTab({ refreshKey, onReturn, query = '' }: { refreshKey: number; onReturn: (inv: Invoice) => void; query?: string }) {
  const [rows, setRows] = useState<InvoiceSummary[] | null>(null)
  const [q, setQ] = useState(query)
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => setQ(query), [query])
  const [open, setOpen] = useState<Invoice | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setRows(await api.listInvoices())
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load bills')
    }
  }, [])
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => void load(), [load, refreshKey])

  if (error) return <p className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900 dark:border-red-900 dark:bg-red-950/50 dark:text-red-100">{error}</p>
  if (!rows) return <Skeleton className="h-48 w-full" />
  if (rows.length === 0)
    return (
      <Card>
        <CardContent className="flex flex-col items-center gap-2 py-16 text-center text-muted-foreground">
          <span className="flex h-16 w-16 items-center justify-center rounded-full bg-accent text-primary">
            <Receipt className="h-8 w-8" />
          </span>
          <p className="font-medium text-foreground">No saved bills yet</p>
          <p className="text-sm">Bills you confirm by voice show up here with their bill number.</p>
        </CardContent>
      </Card>
    )

  const words = q.toLowerCase().split(/\s+/).filter(Boolean)
  const shown = rows.filter((r) => {
    const hay = `${r.bill_number ?? ''} ${r.party_name ?? ''} ${TYPE_LABEL[r.bill_type]}`.toLowerCase()
    return words.every((w) => hay.includes(w))
  })
  const total = rows.reduce((sum, r) => sum + (r.bill_type.endsWith('_RETURN') ? -r.grand_total : r.grand_total), 0)

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-3">
        <StatCard icon={<Receipt className="h-5 w-5" />} label="Saved bills" value={String(rows.length)} />
        <StatCard icon={<IndianRupee className="h-5 w-5" />} label="Total value" value={money(total)} />
      </div>
      <label className="relative block">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by bill no. or party" aria-label="Search saved bills" className="h-10 pl-9" />
      </label>
      <Card className="soft-shadow rounded-2xl">
        <CardContent className="p-0">
          <Table>
            <TableHeader className="bg-muted/50">
              <TableRow>
                <TableHead>Bill no.</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Party</TableHead>
                <TableHead className="hidden sm:table-cell">Date</TableHead>
                <TableHead className="text-right">Items</TableHead>
                <TableHead className="text-right">Total</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {shown.map((r) => (
                <TableRow
                  key={r.id}
                  tabIndex={0}
                  className="cursor-pointer hover:bg-accent/50"
                  onClick={async () => setOpen(await api.getInvoice(r.id))}
                  onKeyDown={async (e) => e.key === 'Enter' && setOpen(await api.getInvoice(r.id))}
                >
                  <TableCell className="font-mono text-xs sm:text-sm">{r.bill_number}</TableCell>
                  <TableCell>
                    <Badge
                      className={
                        r.bill_type.startsWith('SALES')
                          ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-100 dark:bg-emerald-950 dark:text-emerald-300'
                          : 'bg-sky-100 text-sky-800 hover:bg-sky-100 dark:bg-sky-950 dark:text-sky-300'
                      }
                    >
                      {TYPE_LABEL[r.bill_type]}
                    </Badge>
                  </TableCell>
                  <TableCell>{r.party_name ?? <span className="text-muted-foreground">Walk-in</span>}</TableCell>
                  <TableCell className="hidden text-muted-foreground sm:table-cell">{r.saved_at ? date(r.saved_at) : ''}</TableCell>
                  <TableCell className="text-right tabular-nums">{r.item_count}</TableCell>
                  <TableCell className="text-right font-semibold tabular-nums">{money(r.grand_total)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Dialog open={!!open} onOpenChange={(v) => !v && setOpen(null)}>
        <DialogContent className="sm:max-w-xl">
          {open && (
            <>
              <DialogHeader>
                <DialogTitle className="font-mono text-lg">{open.bill_number}</DialogTitle>
                <p className="text-sm text-muted-foreground">
                  {TYPE_LABEL[open.bill_type]} · {open.party_name ?? 'Walk-in customer'}
                </p>
              </DialogHeader>
              <div className="max-h-[50vh] overflow-auto">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Product</TableHead>
                      <TableHead className="text-right">Qty</TableHead>
                      <TableHead className="text-right">Rate</TableHead>
                      <TableHead className="text-right">Disc.</TableHead>
                      <TableHead className="text-right">GST</TableHead>
                      <TableHead className="text-right">Total</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {open.items.map((i) => (
                      <TableRow key={i.id}>
                        <TableCell className="font-medium">{i.product_name}</TableCell>
                        <TableCell className="text-right tabular-nums">{qty(i.quantity)}</TableCell>
                        <TableCell className="text-right tabular-nums">{money(i.rate)}</TableCell>
                        <TableCell className="text-right tabular-nums">{pct(i.discount_pct)}</TableCell>
                        <TableCell className="text-right tabular-nums">{pct(i.gst_rate)}</TableCell>
                        <TableCell className="text-right tabular-nums">{money(i.line_total)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
              <dl className="ml-auto w-full max-w-xs space-y-1 text-sm">
                <Row l="Subtotal" v={money(open.subtotal)} />
                <Row l="Discount" v={money(open.discount_total)} />
                <Row l="GST" v={money(open.gst_total)} />
                <Row l="Freight" v={money(open.freight)} />
                <Row l="Grand total" v={money(open.grand_total)} bold />
              </dl>
              {(open.bill_type === 'SALES' || open.bill_type === 'PURCHASE') && (
                <Button
                  variant="outline"
                  className="h-11 self-start"
                  onClick={async () => {
                    try {
                      const ret = await api.startReturn(open.id)
                      setOpen(null)
                      onReturn(ret)
                    } catch (e) {
                      setError(e instanceof Error ? e.message : 'Could not start the return')
                      setOpen(null)
                    }
                  }}
                >
                  <Undo2 className="mr-2 h-4 w-4" />
                  Return items from this bill
                </Button>
              )}
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function StatCard({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <Card className="soft-shadow rounded-2xl">
      <CardContent className="flex items-center gap-3">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-accent text-primary">{icon}</span>
        <div>
          <p className="text-xs text-muted-foreground">{label}</p>
          <p className="text-xl font-bold tabular-nums">{value}</p>
        </div>
      </CardContent>
    </Card>
  )
}

function Row({ l, v, bold }: { l: string; v: string; bold?: boolean }) {
  return (
    <div className={`flex justify-between ${bold ? 'border-t pt-1 font-bold' : ''}`}>
      <dt className="text-muted-foreground">{l}</dt>
      <dd className="tabular-nums">{v}</dd>
    </div>
  )
}
