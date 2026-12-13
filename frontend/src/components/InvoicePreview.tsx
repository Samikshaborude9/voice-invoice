import { useState } from 'react'
import { FileText, FilePlus2, MessageCircle, Pencil, Plus, Printer, ReceiptText, Save, Trash2, Undo2, UserPlus, X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ChargesFormDialog } from '@/components/ChargesForm'
import { ItemFormDialog } from '@/components/ItemForm'
import { MasterFormDialog, type MasterKind } from '@/components/MasterForm'
import { PaymentCard } from '@/components/PaymentCard'
import { cn } from '@/lib/utils'
import { money, pct, qty } from '@/lib/format'
import { printBill, whatsappLink } from '@/lib/shareBill'
import type { api } from '@/lib/api'
import type { Invoice, InvoiceItem, ItemInput, Party, Product, RateType, StockLocation, TaxType, VoiceReply } from '@/lib/types'

type PatchBody = Parameters<typeof api.patchInvoice>[1]

const TITLES = {
  SALES: 'Sales Bill',
  PURCHASE: 'Purchase Bill',
  SALES_RETURN: 'Sales Return',
  PURCHASE_RETURN: 'Purchase Return',
} as const
const TAX_LABELS: Record<TaxType, string> = { E: 'Tax exclusive', I: 'Tax inclusive', N: 'No tax' }
const RATE_LABELS: Record<RateType, string> = { CASH: 'Cash rate', CREDIT: 'Credit rate', OUTLET: 'Outlet rate', MRP: 'MRP' }

const expText = (d: string | null) => (!d || d.startsWith('2099') ? '' : `exp ${d.slice(5, 7)}/${d.slice(0, 4)}`)

interface Props {
  invoice: Invoice
  parties: Party[]
  locations: StockLocation[]
  products: Product[]
  busy: boolean
  onPatch: (body: PatchBody) => void
  onCommand: (text: string) => void
  onNew: () => void
  /** itemId = null adds a line, otherwise edits that line. Resolves to the server reply. */
  onSaveItem: (itemId: string | null, body: ItemInput) => Promise<VoiceReply | null>
  onRemoveItem: (itemId: string) => void
  /** A master was added from this screen: reload the lists. */
  onMasterAdded: () => void
}

export function InvoicePreview({ invoice, parties, locations, products, busy, onPatch, onCommand, onNew, onSaveItem, onRemoveItem, onMasterAdded }: Props) {
  const [itemForm, setItemForm] = useState<{ item?: InvoiceItem } | null>(null)
  const [quick, setQuick] = useState<{ kind: MasterKind; name?: string } | null>(null)
  const [charges, setCharges] = useState(false)
  const isReturn = invoice.bill_type.endsWith('_RETURN')
  const sales = invoice.bill_type.startsWith('SALES')
  const candidates = parties.filter((p) => p.party_type === (sales ? 'CUSTOMER' : 'SUPPLIER'))
  const locked = invoice.status !== 'DRAFT'
  const billParty = parties.find((p) => p.id === invoice.party_id)
  const editable = !locked && !isReturn

  return (
    <Card className="soft-shadow rounded-2xl py-0">
      <CardHeader className="gap-3 border-b bg-gradient-to-b from-accent/60 to-transparent pb-5 pt-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-lg">
            <FileText className="h-5 w-5 text-primary" />
            {TITLES[invoice.bill_type]}
            {invoice.bill_number && <span className="font-mono text-base text-muted-foreground">{invoice.bill_number}</span>}
          </CardTitle>
          <Badge className={cn('rounded-full px-3', locked ? 'bg-emerald-600 text-white hover:bg-emerald-600' : isReturn ? 'bg-amber-500 text-white hover:bg-amber-500' : 'bg-muted text-muted-foreground hover:bg-muted')}>
            {locked ? 'Saved' : isReturn ? 'Return draft' : 'Draft'}
          </Badge>
        </div>

        <div
          className="flex items-center gap-2"
          data-agent-target={`${sales ? 'customer-select' : 'supplier-select'} party-select`}
          data-agent-value={invoice.party_id ?? ''}
        >
          <span className="w-20 shrink-0 text-sm text-muted-foreground">{sales ? 'Customer' : 'Supplier'}</span>
          <Select
            value={invoice.party_id ? String(invoice.party_id) : 'none'}
            onValueChange={(v) => onPatch({ party_id: v === 'none' ? null : Number(v) })}
            disabled={!editable || busy}
          >
            <SelectTrigger className="h-10 w-full max-w-sm" aria-label={sales ? 'Customer' : 'Supplier'}>
              <SelectValue placeholder={sales ? 'Walk-in customer' : 'Choose supplier'} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">{sales ? 'Walk-in customer' : 'No supplier selected'}</SelectItem>
              {candidates.map((p) => (
                <SelectItem key={p.id} value={String(p.id)}>
                  {p.name}
                  {p.city ? ` · ${p.city}` : ''}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {editable && (
            <Button
              variant="outline"
              size="icon"
              className="h-10 w-10 shrink-0"
              aria-label={sales ? 'Add new customer' : 'Add new supplier'}
              title={sales ? 'Add new customer' : 'Add new supplier'}
              onClick={() => setQuick({ kind: sales ? 'customers' : 'suppliers' })}
            >
              <UserPlus />
            </Button>
          )}
        </div>

        {locations.length > 0 && (
          <div className="flex items-center gap-2" data-agent-target="location-select" data-agent-value={invoice.location_id ?? ''}>
            <span className="w-20 shrink-0 text-sm text-muted-foreground">Stock at</span>
            <Select
              value={invoice.location_id ? String(invoice.location_id) : ''}
              onValueChange={(v) => onPatch({ location_id: Number(v) })}
              disabled={!editable || busy || invoice.items.length > 0}
            >
              <SelectTrigger className="h-10 w-full max-w-sm" aria-label="Stock location">
                <SelectValue placeholder="Choose stock location" />
              </SelectTrigger>
              <SelectContent>
                {locations.map((l) => (
                  <SelectItem key={l.id} value={String(l.id)}>
                    {l.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}

        {!isReturn && (
          <div className="flex flex-wrap items-center gap-2" data-agent-target="tax-type" data-agent-value={invoice.tax_type}>
            <Select value={invoice.tax_type} onValueChange={(v) => onPatch({ tax_type: v as TaxType })} disabled={!editable || busy}>
              <SelectTrigger className="h-9 w-40" aria-label="Tax type">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(Object.keys(TAX_LABELS) as TaxType[]).map((t) => (
                  <SelectItem key={t} value={t}>
                    {TAX_LABELS[t]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {sales && (
              <Select value={invoice.rate_type} onValueChange={(v) => onPatch({ rate_type: v as RateType })} disabled={!editable || busy}>
                <SelectTrigger className="h-9 w-36" aria-label="Rate type">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {(Object.keys(RATE_LABELS) as RateType[]).map((t) => (
                    <SelectItem key={t} value={t}>
                      {RATE_LABELS[t]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
            {invoice.bill_date && <span className="ml-auto text-xs text-muted-foreground">{invoice.bill_date}</span>}
          </div>
        )}
        {invoice.narration && <p className="text-xs text-muted-foreground">Note: {invoice.narration}</p>}
      </CardHeader>

      <CardContent className="p-0">
        {invoice.items.length === 0 ? (
          <div className="flex flex-col items-center gap-2 px-6 py-12 text-center text-muted-foreground">
            <span className="flex h-16 w-16 items-center justify-center rounded-full bg-accent text-primary">
              <FileText className="h-8 w-8" />
            </span>
            <p className="font-medium text-foreground">No items yet</p>
            <p className="max-w-xs text-sm">Say something like “Nexa 5kg 2 packet”, or use Add item.</p>
            {editable && (
              <Button disabled={busy} onClick={() => setItemForm({})} data-agent-target="add-item">
                <Plus /> Add item
              </Button>
            )}
          </div>
        ) : (
          <>
            <div className="hidden sm:block">
              <Table>
                <TableHeader className="bg-muted/50">
                  <TableRow>
                    <TableHead className="w-10">#</TableHead>
                    <TableHead>Product</TableHead>
                    <TableHead className="text-right">Qty</TableHead>
                    <TableHead className="text-right">Rate</TableHead>
                    <TableHead className="text-right">Disc.</TableHead>
                    <TableHead className="text-right">GST</TableHead>
                    <TableHead className="text-right">Total</TableHead>
                    {!locked && <TableHead className="w-20" />}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {invoice.items.map((item) => {
                    const hot = item.id === invoice.highlight_line_id
                    return (
                      <TableRow key={hot ? `${item.id}-${invoice.version}` : item.id} className={cn('hover:bg-accent/40', hot && 'row-flash')}>
                        <TableCell className="text-muted-foreground">{item.line_no}</TableCell>
                        <TableCell className="font-medium">
                          {item.product_name}
                          {hot && <Badge className="ml-2 bg-emerald-600 text-white hover:bg-emerald-600">Updated</Badge>}
                          <BatchLine item={item} />
                        </TableCell>
                        <TableCell className="text-right tabular-nums">
                          {qty(item.quantity)} <span className="text-xs text-muted-foreground">{item.unit}</span>
                          {item.free_qty > 0 && <div className="text-xs text-emerald-700 dark:text-emerald-400">+{qty(item.free_qty)} free</div>}
                        </TableCell>
                        <TableCell className="text-right tabular-nums">{money(item.rate)}</TableCell>
                        <TableCell className="text-right tabular-nums">{pct(item.discount_pct + item.scheme_pct)}</TableCell>
                        <TableCell className="text-right tabular-nums">{pct(invoice.tax_type === 'N' ? 0 : item.gst_rate)}</TableCell>
                        <TableCell className="text-right font-semibold tabular-nums">{money(item.line_total)}</TableCell>
                        {!locked && (
                          <TableCell>
                            <LineActions item={item} busy={busy} onEdit={() => setItemForm({ item })} onRemove={() => onRemoveItem(item.id)} />
                          </TableCell>
                        )}
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
            </div>

            <ul className="divide-y sm:hidden">
              {invoice.items.map((item) => (
                <ItemCard
                  key={item.id === invoice.highlight_line_id ? `${item.id}-${invoice.version}` : item.id}
                  item={item}
                  taxType={invoice.tax_type}
                  hot={item.id === invoice.highlight_line_id}
                  actions={!locked ? <LineActions item={item} busy={busy} onEdit={() => setItemForm({ item })} onRemove={() => onRemoveItem(item.id)} /> : null}
                />
              ))}
            </ul>
          </>
        )}

        {editable && invoice.items.length > 0 && (
          <div className="flex flex-wrap gap-2 border-t px-4 py-3">
            <Button variant="outline" disabled={busy} onClick={() => setItemForm({})} data-agent-target="add-item">
              <Plus /> Add item
            </Button>
          </div>
        )}
        <Totals invoice={invoice} />
        {!locked && (
          <div className="flex justify-end border-t px-4 py-2">
            <Button variant="ghost" size="sm" disabled={busy} onClick={() => setCharges(true)} data-agent-target="charges">
              <ReceiptText /> {isReturn ? 'Note' : 'Freight, discount & payment'}
            </Button>
          </div>
        )}
        {!isReturn && (
          <div data-agent-target="payment">
            <PaymentCard invoice={invoice} busy={busy || locked} onPatch={onPatch} />
          </div>
        )}

        <div className="flex flex-wrap gap-2 border-t bg-muted/20 p-4">
          {locked ? (
            <>
              <Button variant="outline" className="h-11" onClick={() => void printBill(invoice, billParty)}>
                <Printer className="mr-2 h-4 w-4" />
                Print / PDF
              </Button>
              <Button variant="outline" className="h-11 text-emerald-700" asChild>
                <a href={whatsappLink(invoice, billParty)} target="_blank" rel="noreferrer">
                  <MessageCircle className="mr-2 h-4 w-4" />
                  WhatsApp
                </a>
              </Button>
              <Button className="h-11 flex-1" onClick={onNew} data-agent-target="create-invoice">
                <FilePlus2 className="mr-2 h-4 w-4" />
                Start new bill
              </Button>
            </>
          ) : (
            <>
              <Button variant="outline" className="h-11" disabled={busy} onClick={() => onCommand('Undo last')}>
                <Undo2 className="mr-2 h-4 w-4" />
                Undo
              </Button>
              <Button className="h-11 flex-1" disabled={busy || invoice.items.length === 0} onClick={() => onCommand('Save')} data-agent-target="save-invoice">
                <Save className="mr-2 h-4 w-4" />
                {isReturn ? 'Save return' : 'Save bill'}
              </Button>
              <Button variant="ghost" className="h-11 text-muted-foreground" disabled={busy} onClick={() => onCommand('Delete bill')}>
                <Trash2 className="mr-2 h-4 w-4" />
                <span className="sr-only sm:not-sr-only">Delete</span>
              </Button>
            </>
          )}
        </div>
      </CardContent>

      {itemForm && (
        <ItemFormDialog
          invoice={invoice}
          products={products}
          item={itemForm.item}
          onClose={() => setItemForm(null)}
          onSubmit={(body) => onSaveItem(itemForm.item?.id ?? null, body)}
          onNewProduct={(name) => setQuick({ kind: 'products', name })}
        />
      )}
      {charges && <ChargesFormDialog invoice={invoice} onClose={() => setCharges(false)} onSave={onPatch} />}
      {quick && (
        <MasterFormDialog
          kind={quick.kind}
          initial={quick.name ? { name: quick.name } : undefined}
          onClose={() => setQuick(null)}
          onSaved={(created) => {
            const wasParty = quick.kind === 'customers' || quick.kind === 'suppliers'
            setQuick(null)
            onMasterAdded()
            if (wasParty && created) onPatch({ party_id: (created as Party).id })  // pick the new party on this bill
          }}
        />
      )}
    </Card>
  )
}

function LineActions({ item, busy, onEdit, onRemove }: { item: InvoiceItem; busy: boolean; onEdit: () => void; onRemove: () => void }) {
  return (
    <div className="flex justify-end gap-1">
      <Button variant="ghost" size="icon" className="size-10 sm:size-8" disabled={busy} aria-label={`Edit ${item.product_name}`} onClick={onEdit}>
        <Pencil />
      </Button>
      <Button variant="ghost" size="icon" className="size-10 sm:size-8" disabled={busy} aria-label={`Remove ${item.product_name}`} onClick={onRemove}>
        <X className="text-destructive" />
      </Button>
    </div>
  )
}

function BatchLine({ item }: { item: InvoiceItem }) {
  const exp = expText(item.exp_date)
  if (!item.batch_no && !exp && !item.mrp) return null
  return (
    <div className="max-w-[13rem] truncate text-xs font-normal text-muted-foreground" title={`Batch ${item.batch_no ?? 'auto'} ${expText(item.exp_date)}`}>
      {item.batch_no ? `Batch ${item.batch_no}` : 'Batch auto'}
      {exp ? ` · ${exp}` : ''}
      {item.mrp ? ` · MRP ${money(item.mrp)}` : ''}
    </div>
  )
}

function ItemCard({ item, hot, taxType, actions }: { item: InvoiceItem; hot: boolean; taxType: TaxType; actions: React.ReactNode }) {
  const disc = item.discount_pct + item.scheme_pct
  return (
    <li className={cn('flex flex-col gap-1 px-4 py-3', hot && 'row-flash')}>
      <div className="flex items-start justify-between gap-3">
        <span className="font-medium">
          {item.line_no}. {item.product_name}
          {hot && <Badge className="ml-2 bg-emerald-600 text-white hover:bg-emerald-600">Updated</Badge>}
        </span>
        <span className="font-semibold tabular-nums">{money(item.line_total)}</span>
      </div>
      <p className="text-xs text-muted-foreground tabular-nums">
        {qty(item.quantity)} {item.unit}
        {item.free_qty > 0 ? ` + ${qty(item.free_qty)} free` : ''} × {money(item.rate)}
        {disc ? ` · Disc ${pct(disc)}` : ''} · GST {pct(taxType === 'N' ? 0 : item.gst_rate)}
      </p>
      <BatchLine item={item} />
      {actions}
    </li>
  )
}

function Totals({ invoice }: { invoice: Invoice }) {
  const rows: [string, string][] = [
    ['Subtotal', money(invoice.subtotal)],
    ['Total discount', invoice.discount_total ? `− ${money(invoice.discount_total)}` : money(0)],
  ]
  if (invoice.igst_total) rows.push(['IGST', money(invoice.igst_total)])
  else if (invoice.cgst_total || invoice.sgst_total) {
    rows.push(['CGST', money(invoice.cgst_total)], ['SGST', money(invoice.sgst_total)])
  } else rows.push(['GST', money(invoice.gst_total)])
  rows.push(['Freight', money(invoice.freight)])
  if (invoice.postage) rows.push(['Postage', money(invoice.postage)])
  if (invoice.gross_bill_discount) rows.push(['Bill discount', `− ${money(invoice.gross_bill_discount)}`])
  if (invoice.round_off) rows.push(['Round off', `${invoice.round_off > 0 ? '+' : '−'} ${money(Math.abs(invoice.round_off))}`])
  return (
    <dl className="space-y-1.5 border-t bg-muted/40 px-4 py-4 text-sm">
      {rows.map(([label, value]) => (
        <div key={label} className="flex justify-between">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="tabular-nums">{value}</dd>
        </div>
      ))}
      <div className="flex items-baseline justify-between border-t pt-2 text-base font-bold">
        <dt>Grand total</dt>
        <dd className="rounded-lg bg-primary/10 px-3 py-1 text-2xl tabular-nums text-primary">{money(invoice.grand_total)}</dd>
      </div>
    </dl>
  )
}
