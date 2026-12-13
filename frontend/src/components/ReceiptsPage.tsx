import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { ArrowDownLeft, ArrowUpRight, Loader2, Mic, Undo2 } from 'lucide-react'
import { toast } from 'sonner'
import { useConfirm } from '@/components/ConfirmDialog'
import { ErrorState } from '@/components/ErrorState'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { api } from '@/lib/api'
import { date, money } from '@/lib/format'
import type { PartyBalance, Receipt } from '@/lib/types'

const MODE_LABEL = { CASH: 'Cash', UPI: 'UPI', BANK: 'Bank' } as const

/** "₹1,200 due" / "₹300 advance" / "Settled", from the party's point of view. */
function balanceLabel(b: PartyBalance) {
  if (Math.abs(b.outstanding) < 0.005) return <span className="text-muted-foreground">Settled</span>
  if (b.outstanding < 0) return <span className="text-sky-700 dark:text-sky-300">{money(-b.outstanding)} advance</span>
  return (
    <span className={b.party_type === 'CUSTOMER' ? 'text-amber-700 dark:text-amber-300' : 'text-rose-700 dark:text-rose-300'}>
      {money(b.outstanding)} {b.party_type === 'CUSTOMER' ? 'due' : 'to pay'}
    </span>
  )
}

export function ReceiptsPage({ refreshKey, onChanged }: { refreshKey: number; onChanged: () => void }) {
  const [balances, setBalances] = useState<PartyBalance[] | null>(null)
  const [receipts, setReceipts] = useState<Receipt[] | null>(null)
  const [side, setSide] = useState<'CUSTOMER' | 'SUPPLIER'>('CUSTOMER')
  const [error, setError] = useState<string | null>(null)
  // record form
  const [partyId, setPartyId] = useState('')
  const [direction, setDirection] = useState<Receipt['direction']>('RECEIVED')
  const [amount, setAmount] = useState('')
  const [mode, setMode] = useState<Receipt['mode']>('CASH')
  const [busy, setBusy] = useState(false)
  const confirm = useConfirm()

  const load = useCallback(async () => {
    try {
      const [b, r] = await Promise.all([api.partyBalances(), api.receipts()])
      setBalances(b)
      setReceipts(r)
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load udhaar')
    }
  }, [])
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => void load(), [load, refreshKey])

  const totals = useMemo(() => {
    const sum = (t: PartyBalance['party_type']) =>
      (balances ?? []).filter((b) => b.party_type === t && b.outstanding > 0).reduce((s, b) => s + b.outstanding, 0)
    return { owedToYou: sum('CUSTOMER'), youOwe: sum('SUPPLIER') }
  }, [balances])

  const pick = (b: PartyBalance) => {
    setPartyId(String(b.party_id))
    setDirection(b.party_type === 'CUSTOMER' ? 'RECEIVED' : 'PAID')
    if (b.outstanding > 0) setAmount(String(b.outstanding))
  }

  async function record(e: FormEvent) {
    e.preventDefault()
    const value = Number(amount)
    if (!partyId || !(value > 0)) return
    setBusy(true)
    try {
      const res = await api.createReceipt({ party_id: Number(partyId), direction, amount: value, mode })
      const r = res.receipt
      toast.success(`${r.receipt_number} saved`, {
        description: res.advance > 0 ? `${money(res.advance)} kept as advance.` : `${r.party_name}: balance ${money(res.outstanding)}`,
      })
      setAmount('')
      onChanged()
      await load()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not save')
    } finally {
      setBusy(false)
    }
  }

  async function reverse(r: Receipt) {
    const ok = await confirm({
      title: `Reverse ${r.receipt_number}?`,
      description: `${money(r.amount)} ${r.direction === 'RECEIVED' ? 'received from' : 'paid to'} ${r.party_name} will be cancelled and their balance updated.`,
      confirmLabel: `Reverse ${money(r.amount)}`,
      destructive: true,
    })
    if (!ok) return
    try {
      await api.reverseReceipt(r.id)
      toast.success(`${r.receipt_number} reversed`)
      onChanged()
      await load()
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not reverse')
    }
  }

  if (error) return <ErrorState title="Could not load udhaar" message={error} onRetry={load} />
  if (!balances || !receipts) return <Skeleton className="h-64 w-full" />

  const shown = balances.filter((b) => b.party_type === side)

  return (
    <div className="fade-up flex flex-col gap-4">
      <div>
        <h2 className="text-2xl font-bold tracking-tight">Udhaar</h2>
        <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <Mic className="h-4 w-4" /> Say “Rahul ne 500 diye” or “Supplier Patil ko 2000 UPI se diye” to the assistant, from any screen.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Card className="soft-shadow rounded-2xl">
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">Customers owe you</p>
            <p className="text-2xl font-bold tabular-nums text-amber-700 dark:text-amber-300">{money(totals.owedToYou)}</p>
          </CardContent>
        </Card>
        <Card className="soft-shadow rounded-2xl">
          <CardContent className="p-4">
            <p className="text-sm text-muted-foreground">You owe suppliers</p>
            <p className="text-2xl font-bold tabular-nums text-rose-700 dark:text-rose-300">{money(totals.youOwe)}</p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="soft-shadow rounded-2xl lg:col-span-3">
          <CardContent className="space-y-3 p-4">
            <ToggleGroup type="single" value={side} onValueChange={(v) => v && setSide(v as typeof side)} className="justify-start">
              <ToggleGroupItem value="CUSTOMER">Customers</ToggleGroupItem>
              <ToggleGroupItem value="SUPPLIER">Suppliers</ToggleGroupItem>
            </ToggleGroup>
            <div className="max-h-80 overflow-auto">
              <Table>
                <TableBody>
                  {shown.map((b) => (
                    <TableRow key={b.party_id} role="button"
                      tabIndex={0}
                      aria-label={`Record money for ${b.name}`}
                      className="cursor-pointer hover:bg-accent/50 focus-visible:bg-accent/50 focus-visible:outline-none"
                      onClick={() => pick(b)}
                      onKeyDown={(e) => {
                        if (e.key !== 'Enter' && e.key !== ' ') return
                        e.preventDefault()
                        pick(b)
                      }}
                    >
                      <TableCell className="font-medium">
                        {b.name}
                        {b.city && <span className="ml-1 text-xs text-muted-foreground">{b.city}</span>}
                      </TableCell>
                      <TableCell className="text-right font-semibold tabular-nums">{balanceLabel(b)}</TableCell>
                    </TableRow>
                  ))}
                  {shown.length === 0 && (
                    <TableRow>
                      <TableCell className="py-8 text-center text-muted-foreground">No {side === 'CUSTOMER' ? 'customers' : 'suppliers'} yet.</TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>

        <form onSubmit={record} className="soft-shadow space-y-3 rounded-2xl border bg-card p-4 lg:col-span-2">
          <h3 className="font-semibold">Record money</h3>
          <ToggleGroup type="single" value={direction} onValueChange={(v) => v && setDirection(v as Receipt['direction'])} className="justify-start" data-agent-target="receipt-direction">
            <ToggleGroupItem value="RECEIVED">
              <ArrowDownLeft className="mr-1 h-4 w-4" /> Received
            </ToggleGroupItem>
            <ToggleGroupItem value="PAID">
              <ArrowUpRight className="mr-1 h-4 w-4" /> Paid
            </ToggleGroupItem>
          </ToggleGroup>
          <Select value={partyId} onValueChange={setPartyId}>
            <SelectTrigger className="h-10" aria-label="Party" data-agent-target="receipt-party" data-agent-value={partyId}>
              <SelectValue placeholder="Choose a party" />
            </SelectTrigger>
            <SelectContent>
              {balances.map((b) => (
                <SelectItem key={b.party_id} value={String(b.party_id)}>
                  {b.name} · {b.party_type === 'CUSTOMER' ? 'customer' : 'supplier'}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Input type="number" inputMode="decimal" min="0.01" step="0.01" placeholder="Amount ₹" data-agent-target="receipt-amount" value={amount} onChange={(e) => setAmount(e.target.value)} className="h-10" aria-label="Amount" />
          <ToggleGroup type="single" value={mode} onValueChange={(v) => v && setMode(v as Receipt['mode'])} className="justify-start" data-agent-target="receipt-mode">
            {(['CASH', 'UPI', 'BANK'] as const).map((m) => (
              <ToggleGroupItem key={m} value={m}>
                {MODE_LABEL[m]}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
          <Button type="submit" className="w-full" disabled={busy || !partyId || !(Number(amount) > 0)} data-agent-target="receipt-save">
            {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Save
          </Button>
        </form>
      </div>

      <Card className="soft-shadow rounded-2xl">
        <CardContent className="p-0">
          <Table>
            <TableHeader className="bg-muted/50">
              <TableRow>
                <TableHead>No.</TableHead>
                <TableHead>Party</TableHead>
                <TableHead className="hidden sm:table-cell">Date</TableHead>
                <TableHead>Mode</TableHead>
                <TableHead className="text-right">Amount</TableHead>
                <TableHead className="w-10" />
              </TableRow>
            </TableHeader>
            <TableBody>
              {receipts.map((r) => {
                const reversed = r.status === 'REVERSED'
                return (
                  <TableRow key={r.id} className={reversed ? 'opacity-50' : undefined}>
                    <TableCell className="font-mono text-xs sm:text-sm">{r.receipt_number}</TableCell>
                    <TableCell>
                      {r.party_name}
                      {reversed && <Badge variant="outline" className="ml-2">Reversed</Badge>}
                    </TableCell>
                    <TableCell className="hidden text-muted-foreground sm:table-cell">{r.created_at ? date(r.created_at) : r.receipt_date}</TableCell>
                    <TableCell>{MODE_LABEL[r.mode]}</TableCell>
                    <TableCell className={`text-right font-semibold tabular-nums ${reversed ? 'line-through' : r.direction === 'RECEIVED' ? 'text-emerald-700 dark:text-emerald-300' : 'text-rose-700 dark:text-rose-300'}`}>
                      {r.direction === 'RECEIVED' ? '+' : '−'}
                      {money(r.amount)}
                    </TableCell>
                    <TableCell>
                      {!reversed && (
                        <Button variant="ghost" size="icon" aria-label={`Reverse ${r.receipt_number}`} title="Reverse" onClick={() => void reverse(r)}>
                          <Undo2 className="h-4 w-4" />
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                )
              })}
              {receipts.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="py-10 text-center text-muted-foreground">
                    No money received or paid yet.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  )
}
