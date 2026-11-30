import { useEffect, useState } from 'react'
import { Banknote, Landmark, ReceiptText } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import { money } from '@/lib/format'
import type { Invoice, Outstanding } from '@/lib/types'

interface Props {
  invoice: Invoice
  busy: boolean
  onPatch: (body: { pay_mode?: 'CASH' | 'CREDIT' }) => void
}

/** Cash / bank / credit split plus the party's outstanding balance and credit limit. */
export function PaymentCard({ invoice, busy, onPatch }: Props) {
  const [owed, setOwed] = useState<Outstanding | null>(null)

  useEffect(() => {
    let alive = true
    if (!invoice.party_id) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setOwed(null)
      return
    }
    api
      .outstanding(invoice.party_id)
      .then((o) => alive && setOwed(o))
      .catch(() => alive && setOwed(null))
    return () => {
      alive = false
    }
  }, [invoice.party_id, invoice.status, invoice.version])

  const credit = invoice.credit_amount
  const limit = owed?.credit_limit ?? null
  const projected = owed ? owed.outstanding + credit : null
  const overLimit = invoice.bill_type === 'SALES' && limit != null && limit > 0 && projected != null && projected > limit

  return (
    <section aria-label="Payment" className="space-y-3 border-t px-4 py-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Payment</h3>
        <div className="flex gap-1" role="group" aria-label="Payment mode">
          {(['CASH', 'CREDIT'] as const).map((m) => (
            <Button
              key={m}
              size="sm"
              variant={invoice.pay_mode === m ? 'default' : 'outline'}
              disabled={busy}
              onClick={() => onPatch({ pay_mode: m })}
            >
              {m === 'CASH' ? 'Cash' : 'Credit (udhaar)'}
            </Button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2 text-sm">
        <Chip icon={<Banknote className="h-4 w-4" />} label="Cash" value={invoice.cash_paid} />
        <Chip icon={<Landmark className="h-4 w-4" />} label={invoice.bank_mode ? `Bank · ${invoice.bank_mode}` : 'Bank'} value={invoice.bank_paid} />
        <Chip icon={<ReceiptText className="h-4 w-4" />} label="Credit" value={credit} warn={overLimit} />
      </div>

      {owed && (
        <p className={`text-xs ${overLimit ? 'font-medium text-red-700 dark:text-red-400' : 'text-muted-foreground'}`}>
          {owed.name}: owes {money(owed.outstanding)}
          {limit != null && limit > 0 ? ` · credit limit ${money(limit)}` : ''}
          {overLimit ? ' — this bill would cross the limit' : ''}
        </p>
      )}
      <p className="text-xs text-muted-foreground">Say “cash 500, bank 300, baki udhaar” to split the payment.</p>
    </section>
  )
}

function Chip({ icon, label, value, warn }: { icon: React.ReactNode; label: string; value: number; warn?: boolean }) {
  return (
    <div className={`rounded-lg border px-3 py-2 ${warn ? 'border-red-300 bg-red-50 dark:border-red-800 dark:bg-red-950/40' : 'bg-background'}`}>
      <div className="flex items-center gap-1 text-xs text-muted-foreground">
        {icon}
        {label}
      </div>
      <div className="font-semibold tabular-nums">{money(value)}</div>
    </div>
  )
}
