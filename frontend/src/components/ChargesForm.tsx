import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import type { api } from '@/lib/api'
import type { Invoice } from '@/lib/types'

type PatchBody = Parameters<typeof api.patchInvoice>[1]

const toNum = (v: string) => (v.trim() === '' ? 0 : Number(v))

/** Freight, postage, bill discount, payment split, and the purchase-side supplier bill no. / vehicle. */
export function ChargesFormDialog({ invoice, onClose, onSave }: { invoice: Invoice; onClose: () => void; onSave: (body: PatchBody) => void }) {
  const purchase = invoice.bill_type === 'PURCHASE'
  const credit = invoice.pay_mode === 'CREDIT'
  const [v, setV] = useState({
    freight: invoice.freight ? String(invoice.freight) : '',
    postage: invoice.postage ? String(invoice.postage) : '',
    discount: invoice.gross_bill_discount ? String(invoice.gross_bill_discount) : '',
    cash: invoice.cash_paid ? String(invoice.cash_paid) : '',
    bank: invoice.bank_paid ? String(invoice.bank_paid) : '',
    bank_mode: invoice.bank_mode ?? '',
    supplier_bill_no: invoice.supplier_bill_no ?? '',
    narration: invoice.narration ?? '',
  })
  const set = (k: keyof typeof v, value: string) => setV((cur) => ({ ...cur, [k]: value }))

  const field = (key: keyof typeof v, label: string, text = false, hint?: string) => (
    <label className="flex flex-col gap-1 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <Input
        value={v[key]}
        onChange={(e) => set(key, e.target.value)}
        type={text ? 'text' : 'number'}
        step="any"
        min={text ? undefined : 0}
        inputMode={text ? undefined : 'decimal'}
        className="h-10"
      />
      {hint && <span className="text-xs text-muted-foreground">{hint}</span>}
    </label>
  )

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            const body: PatchBody = {
              freight: toNum(v.freight), postage: toNum(v.postage), gross_bill_discount: toNum(v.discount),
              narration: v.narration,
            }
            if (invoice.bill_type === 'SALES' || purchase) {
              body.bank_paid = toNum(v.bank)
              body.bank_mode = v.bank_mode
              if (credit) body.cash_paid = toNum(v.cash)
            }
            if (purchase) body.supplier_bill_no = v.supplier_bill_no
            onSave(body)
            onClose()
          }}
        >
          <DialogHeader>
            <DialogTitle>Charges &amp; payment</DialogTitle>
          </DialogHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            {field('freight', 'Freight (₹)')}
            {field('postage', 'Postage (₹)')}
            {field('discount', 'Bill discount (₹)')}
            {purchase && field('supplier_bill_no', 'Supplier bill no.', true)}
            {field('bank', 'Paid by bank / UPI (₹)')}
            {field('bank_mode', 'Bank mode', true, 'UPI, NEFT, cheque ...')}
            {credit && field('cash', 'Cash paid now (₹)', false, 'The rest stays as credit (udhaar)')}
            {!credit && <p className="self-end text-xs text-muted-foreground">Cash is the bill total minus the bank amount. Switch to Credit to leave an amount unpaid.</p>}
            <div className="sm:col-span-2">{field('narration', 'Note on the bill', true)}</div>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit">Apply</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
