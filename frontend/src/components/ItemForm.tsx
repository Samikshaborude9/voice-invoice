import { useMemo, useState } from 'react'
import { AlertCircle, Plus } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { qty } from '@/lib/format'
import type { Invoice, InvoiceItem, ItemInput, Product, VoiceReply } from '@/lib/types'

interface Props {
  invoice: Invoice
  products: Product[]
  /** Present => edit this line, absent => add a new line. */
  item?: InvoiceItem
  onClose: () => void
  onSubmit: (body: ItemInput) => Promise<VoiceReply | null>
  onNewProduct: (typedName: string) => void
}

const num = (v: string) => (v.trim() === '' ? undefined : Number(v))
const numOr0 = (v: string, editing: boolean) => (v.trim() === '' ? (editing ? 0 : undefined) : Number(v)) // blank on an edit clears it

/** Manual bill line: pick a product, type the numbers. Batch / stock / GST rules are the same as for voice. */
export function ItemFormDialog({ invoice, products, item, onClose, onSubmit, onNewProduct }: Props) {
  const purchase = invoice.bill_type === 'PURCHASE'
  const [search, setSearch] = useState(item?.product_name ?? '')
  const [v, setV] = useState({
    quantity: item ? String(item.quantity) : '',
    rate: item ? String(item.rate) : '',
    discount: item && item.discount_pct ? String(item.discount_pct) : '',
    gst: item ? String(item.gst_rate) : '',
    free_qty: item && item.free_qty ? String(item.free_qty) : '',
    scheme: item && item.scheme_pct ? String(item.scheme_pct) : '',
    mrp: item && item.mrp ? String(item.mrp) : '',
    batch_no: item?.batch_no ?? '',
    expiry: item?.exp_date && !item.exp_date.startsWith('2099') ? item.exp_date.slice(0, 7) : '',
  })
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const product = useMemo(() => {
    if (item) return products.find((p) => p.id === item.product_id)
    const q = search.trim().toLowerCase()
    return products.find((p) => p.name.toLowerCase() === q || `${p.name} (${p.sku})`.toLowerCase() === q)
  }, [item, products, search])
  const suggestions = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (item || !q || product) return []
    return products.filter((p) => p.is_active && (p.name.toLowerCase().includes(q) || p.sku.toLowerCase().includes(q))).slice(0, 6)
  }, [item, product, products, search])

  const set = (k: keyof typeof v, value: string) => setV((cur) => ({ ...cur, [k]: value }))

  const submit = async () => {
    if (!product) return setError('Choose a product from the list')
    const quantity = num(v.quantity)
    if (!quantity || quantity <= 0) return setError('Enter a quantity')
    setSaving(true)
    setError(null)
    const body: ItemInput = {
      product_id: product.id, quantity, rate: num(v.rate), gst: num(v.gst), discount: numOr0(v.discount, !!item), free_qty: numOr0(v.free_qty, !!item),
      ...(purchase
        ? { scheme: numOr0(v.scheme, !!item), mrp: num(v.mrp), batch_no: v.batch_no.trim() || undefined, expiry: v.expiry ? `${v.expiry}-28` : undefined }
        : {}),
    }
    const reply = await onSubmit(body)
    setSaving(false)
    if (!reply) return setError('Could not save the line. Check the message above and try again.')
    const problem = reply.messages.find((m) => m.kind === 'error')
    if (problem) return setError(problem.text)
    onClose()
  }

  const field = (key: keyof typeof v, label: string, props: { type?: string; hint?: string; placeholder?: string; target?: string } = {}) => (
    <label className="flex flex-col gap-1 text-sm" data-agent-target={props.target}>
      <span className="text-muted-foreground">{label}</span>
      <Input
        value={v[key]}
        onChange={(e) => set(key, e.target.value)}
        type={props.type ?? 'number'}
        step="any"
        min={props.type ? undefined : 0}
        inputMode={props.type ? undefined : 'decimal'}
        placeholder={props.placeholder}
        className="h-10"
      />
      {props.hint && <span className="text-xs text-muted-foreground">{props.hint}</span>}
    </label>
  )

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            void submit()
          }}
        >
          <DialogHeader>
            <DialogTitle>{item ? `Edit line ${item.line_no}` : 'Add item'}</DialogTitle>
          </DialogHeader>

          <div className="flex flex-col gap-1 text-sm" data-agent-target="product-select" data-agent-value={product?.id ?? ''}>
            <span className="text-muted-foreground">Product</span>
            <div className="flex gap-2">
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                disabled={!!item}
                placeholder="Type to search products"
                className="h-10"
                autoFocus={!item}
                aria-label="Product"
              />
              {!item && (
                <Button type="button" variant="outline" className="h-10 shrink-0" onClick={() => onNewProduct(search)}>
                  <Plus /> New
                </Button>
              )}
            </div>
            {suggestions.length > 0 && (
              <ul className="max-h-44 overflow-auto rounded-lg border bg-popover text-popover-foreground">
                {suggestions.map((p) => (
                  <li key={p.id}>
                    <button
                      type="button"
                      className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left hover:bg-accent"
                      onClick={() => {
                        setSearch(p.name)
                        setV((cur) => ({ ...cur, gst: String(p.gst_rate) }))
                      }}
                    >
                      <span>{p.name}</span>
                      <span className="text-xs text-muted-foreground">
                        {qty(p.stock_qty)} {p.unit}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {product && (
              <span className="text-xs text-muted-foreground">
                {product.category} · {qty(product.stock_qty)} {product.unit} in stock · {purchase ? 'last purchase' : 'sale'} ₹
                {purchase ? product.purchase_price : product.sale_price}
              </span>
            )}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            {field('quantity', `Quantity${product ? ` (${product.unit})` : ''}`, { target: 'quantity-input' })}
            {field('rate', 'Rate (₹)', { placeholder: 'Automatic', hint: purchase ? 'Empty = last purchase price' : 'Empty = batch sale rate', target: 'rate-input' })}
            {field('discount', 'Discount %')}
            {field('gst', 'GST %')}
            {field('free_qty', 'Free quantity')}
            {purchase && !item?.ref_item_id && (
              <>
                {field('scheme', 'Scheme %')}
                {field('mrp', 'MRP (₹)')}
                {field('batch_no', 'Batch no.', { type: 'text', hint: 'Empty = automatic' })}
                {field('expiry', 'Expiry', { type: 'month' })}
              </>
            )}
          </div>
          {!purchase && !item && <p className="text-xs text-muted-foreground">The earliest-expiry batch with stock is picked automatically (FEFO).</p>}

          {error && (
            <Alert variant="destructive">
              <AlertCircle />
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={saving} data-agent-target="add-to-bill">
              {saving ? 'Saving…' : item ? 'Update line' : 'Add to bill'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
