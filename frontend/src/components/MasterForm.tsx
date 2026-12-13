import { useEffect, useState } from 'react'
import { AlertCircle } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { ApiError, api } from '@/lib/api'
import type { AccGroup, Category, Unit } from '@/lib/types'

export type MasterKind = 'products' | 'customers' | 'suppliers' | 'locations' | 'categories' | 'units' | 'groups' | 'ledgers'

export const SINGULAR: Record<MasterKind, string> = {
  products: 'product',
  customers: 'customer',
  suppliers: 'supplier',
  locations: 'stock location',
  categories: 'category',
  units: 'unit',
  groups: 'account group',
  ledgers: 'ledger',
}

interface FieldDef {
  key: string
  label: string
  type?: 'text' | 'number' | 'check' | 'select'
  options?: { value: string; label: string }[]
  list?: string
  required?: boolean
  hint?: string
}

const PARTY_FIELDS: FieldDef[] = [
  { key: 'name', label: 'Name', required: true },
  { key: 'phone', label: 'Mobile (10 digits)' },
  { key: 'city', label: 'City' },
  { key: 'gstin', label: 'GSTIN', hint: '15 characters, like 27ABCDE1234F1Z5' },
  { key: 'address', label: 'Address' },
  { key: 'credit_limit', label: 'Credit limit (₹)', type: 'number' },
  { key: 'opening_balance', label: 'Opening balance (₹)', type: 'number', hint: 'Amount already owed' },
]

const NATURES = ['Assets', 'Liabilities', 'Income', 'Expenses']
const BANK_GROUP_IDS = ['7', '8']

function fieldsFor(kind: MasterKind, adding: boolean, groups: AccGroup[], values: Record<string, string | boolean>): FieldDef[] {
  if (kind === 'groups')
    return [
      { key: 'name', label: 'Group name', required: true },
      {
        key: 'under_group_id', label: 'Under group', type: 'select',
        options: [{ value: '', label: '— none (top level) —' }, ...groups.map((g) => ({ value: String(g.id), label: g.name }))],
      },
      { key: 'nature', label: 'Nature', type: 'select', options: [{ value: '', label: 'Same as parent' }, ...NATURES.map((n) => ({ value: n, label: n }))] },
      { key: 'affect_gross_profit', label: 'Affects gross profit', type: 'select', options: [{ value: 'N', label: 'No' }, { value: 'Y', label: 'Yes' }] },
    ]
  if (kind === 'ledgers') {
    const bank = BANK_GROUP_IDS.includes(String(values.group_id ?? ''))
    return [
      { key: 'name', label: 'Ledger name', required: true },
      {
        key: 'group_id', label: 'Group', type: 'select', required: true,
        options: [{ value: '', label: 'Choose group' }, ...groups.map((g) => ({ value: String(g.id), label: g.name }))],
      },
      { key: 'opening_balance', label: 'Opening balance (₹)', type: 'number' },
      { key: 'dr_cr_type', label: 'Balance type', type: 'select', options: [{ value: 'DR', label: 'Debit (DR)' }, { value: 'CR', label: 'Credit (CR)' }] },
      { key: 'contact', label: 'Mobile (10 digits)' },
      { key: 'gstin', label: 'GSTIN' },
      { key: 'pan', label: 'PAN', hint: 'Like ABCDE1234F' },
      { key: 'address', label: 'Address' },
      { key: 'description', label: 'Description' },
      ...(bank
        ? ([
            { key: 'bank_name', label: 'Bank name' },
            { key: 'account_no', label: 'Account number', hint: '9–18 digits' },
            { key: 'ifsc_code', label: 'IFSC code', hint: 'Like SBIN0001234' },
            { key: 'upi_id', label: 'UPI ID', hint: 'Like shop@okbank' },
            { key: 'is_default_bank', label: 'Default bank', type: 'check' },
          ] as FieldDef[])
        : []),
    ]
  }
  if (kind === 'products')
    return [
      { key: 'name', label: 'Name', required: true },
      { key: 'category', label: 'Category', list: 'dl-categories', required: true, hint: 'Pick one or type a new category' },
      { key: 'unit', label: 'Unit', list: 'dl-units', required: true, hint: 'bag, packet, bottle ...' },
      { key: 'hsn_code', label: 'HSN code' },
      { key: 'gst_rate', label: 'GST %', type: 'number' },
      { key: 'sale_price', label: 'Sale price (₹)', type: 'number' },
      { key: 'purchase_price', label: 'Purchase price (₹)', type: 'number' },
      { key: 'reorder_level', label: 'Reorder level', type: 'number', hint: 'Shown as Low below this' },
      ...(adding ? [{ key: 'opening_qty', label: 'Opening stock', type: 'number' as const, hint: 'Goes to the default location' }] : []),
    ]
  if (kind === 'customers' || kind === 'suppliers') return PARTY_FIELDS
  if (kind === 'locations')
    return [
      { key: 'name', label: 'Location name', required: true },
      { key: 'default_purchase', label: 'Default for purchase bills', type: 'check' },
      { key: 'default_sales', label: 'Default for sales bills', type: 'check' },
    ]
  return [{ key: 'name', label: kind === 'categories' ? 'Category name' : 'Unit name', required: true }]
}

type Values = Record<string, string | boolean>

export function errorText(err: unknown): string {
  return err instanceof ApiError ? err.message : 'Something went wrong. Please try again.'
}

export interface MasterFormProps {
  kind: MasterKind
  /** Present => edit that row, absent => add. */
  edit?: { id: number; row: Record<string, unknown> }
  /** Pre-filled values when adding (e.g. a name the user already typed). */
  initial?: Record<string, string>
  onClose: () => void
  /** Called after a successful save. `created` is the new record when adding. */
  onSaved: (created?: unknown) => void
}

/** The one add / edit form for every master. Used by the Masters tab and by quick-add buttons on the bill. */
export function MasterFormDialog({ kind, edit, initial, onClose, onSaved }: MasterFormProps) {
  const adding = !edit
  const [groups, setGroups] = useState<AccGroup[]>([])
  const [values, setValues] = useState<Values>(() => {
    const out: Values = kind === 'products' && adding ? { unit: 'pcs', gst_rate: '18' } : kind === 'ledgers' ? { dr_cr_type: 'DR' } : kind === 'groups' ? { affect_gross_profit: 'N' } : {}
    for (const f of fieldsFor(kind, adding, [], { group_id: '7' })) {
      const v = edit?.row[f.key] ?? initial?.[f.key]
      if (v !== undefined) out[f.key] = f.type === 'check' ? Boolean(v) : v == null ? '' : String(v)
    }
    return out
  })
  const fields = fieldsFor(kind, adding, groups, values)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [categories, setCategories] = useState<Category[]>([])
  const [units, setUnits] = useState<Unit[]>([])

  useEffect(() => {
    if (kind === 'groups' || kind === 'ledgers') api.groups().then(setGroups).catch(() => undefined)
    if (kind !== 'products') return
    api.categories().then(setCategories).catch(() => undefined)
    api.units().then(setUnits).catch(() => undefined)
  }, [kind])

  const submit = async () => {
    const text = (k: string) => String(values[k] ?? '').trim()
    const num = (k: string) => (text(k) === '' ? undefined : Number(text(k)))
    for (const f of fields) if (f.required && !text(f.key)) return setError(`${f.label} is required`)
    setSaving(true)
    setError(null)
    try {
      let created: unknown
      if (kind === 'products') {
        const body = {
          name: text('name'), category: text('category'), unit: text('unit'), hsn_code: text('hsn_code') || null,
          gst_rate: num('gst_rate'), sale_price: num('sale_price'), purchase_price: num('purchase_price'), reorder_level: num('reorder_level'),
        }
        created = adding ? await api.createProduct({ ...body, opening_qty: num('opening_qty') ?? null }) : await api.updateProduct(edit.id, body)
      } else if (kind === 'customers' || kind === 'suppliers') {
        const body = {
          name: text('name'), phone: text('phone') || null, city: text('city') || null, gstin: text('gstin') || null,
          address: text('address') || null, credit_limit: num('credit_limit') ?? null, opening_balance: num('opening_balance') ?? null,
        }
        created = adding
          ? await api.createParty({ ...body, party_type: kind === 'customers' ? 'CUSTOMER' : 'SUPPLIER' })
          : await api.updateParty(edit.id, body)
      } else if (kind === 'locations') {
        const body = { name: text('name'), default_purchase: Boolean(values.default_purchase), default_sales: Boolean(values.default_sales) }
        created = adding ? await api.createLocation(body) : await api.updateLocation(edit.id, body)
      } else if (kind === 'groups') {
        const body = { name: text('name'), under_group_id: num('under_group_id') ?? null, nature: text('nature') || null, affect_gross_profit: text('affect_gross_profit') || 'N' }
        created = adding ? await api.createGroup(body) : await api.updateGroup(edit.id, body)
      } else if (kind === 'ledgers') {
        const body: Record<string, unknown> = {
          name: text('name'), group_id: num('group_id'), opening_balance: num('opening_balance') ?? 0, dr_cr_type: text('dr_cr_type') || 'DR',
          contact: text('contact') || null, gstin: text('gstin') || null, pan: text('pan') || null, address: text('address') || null,
          description: text('description') || null,
        }
        if (['7', '8'].includes(text('group_id'))) {
          Object.assign(body, { bank_name: text('bank_name') || null, account_no: text('account_no') || null, ifsc_code: text('ifsc_code') || null,
            upi_id: text('upi_id') || null, is_default_bank: Boolean(values.is_default_bank) })
        }
        created = adding ? await api.createLedger(body) : await api.updateLedger(edit.id, body)
      } else if (kind === 'categories') {
        created = adding ? await api.createCategory(text('name')) : await api.renameCategory(edit.id, text('name'))
      } else {
        created = adding ? await api.createUnit(text('name')) : await api.renameUnit(edit.id, text('name'))
      }
      onSaved(created)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setSaving(false)
    }
  }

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
            <DialogTitle>
              {adding ? 'Add' : 'Edit'} {SINGULAR[kind]}
            </DialogTitle>
          </DialogHeader>
          <div className="grid gap-3 sm:grid-cols-2">
            {fields.map((f) =>
              f.type === 'check' ? (
                <label key={f.key} className="flex items-center gap-2 text-sm sm:col-span-2">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-primary"
                    checked={Boolean(values[f.key])}
                    onChange={(e) => setValues({ ...values, [f.key]: e.target.checked })}
                  />
                  {f.label}
                </label>
              ) : f.type === 'select' ? (
                <label key={f.key} className="flex flex-col gap-1 text-sm">
                  <span className="text-muted-foreground">
                    {f.label}
                    {f.required && ' *'}
                  </span>
                  <select
                    value={String(values[f.key] ?? '')}
                    onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                    className="h-10 rounded-lg border border-input bg-background px-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {f.options?.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </label>
              ) : (
                <label
                  key={f.key}
                  className={`flex flex-col gap-1 text-sm ${f.key === 'name' || f.key === 'address' ? 'sm:col-span-2' : ''}`}
                  data-agent-target={f.key === 'name' ? 'master-name' : undefined}
                >
                  <span className="text-muted-foreground">
                    {f.label}
                    {f.required && ' *'}
                  </span>
                  <Input
                    value={String(values[f.key] ?? '')}
                    type={f.type === 'number' ? 'number' : 'text'}
                    step={f.type === 'number' ? 'any' : undefined}
                    min={f.type === 'number' ? 0 : undefined}
                    list={f.list}
                    inputMode={f.type === 'number' ? 'decimal' : undefined}
                    onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
                    className="h-10"
                    autoFocus={f.key === 'name'}
                  />
                  {f.hint && <span className="text-xs text-muted-foreground">{f.hint}</span>}
                </label>
              ),
            )}
          </div>
          <datalist id="dl-categories">
            {categories.map((c) => (
              <option key={c.id} value={c.name} />
            ))}
          </datalist>
          <datalist id="dl-units">
            {units.map((u) => (
              <option key={u.id} value={u.name} />
            ))}
          </datalist>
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
            <Button type="submit" disabled={saving} data-agent-target="master-save">
              {saving ? 'Saving…' : 'Save'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
