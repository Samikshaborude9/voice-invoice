import { useCallback, useEffect, useState } from 'react'
import { AlertCircle, Mic, Pencil, Plus, Power, Search, Trash2 } from 'lucide-react'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useConfirm } from '@/components/ConfirmDialog'
import { MasterFormDialog, errorText, type MasterKind } from '@/components/MasterForm'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { api } from '@/lib/api'
import { moneyShort, qty } from '@/lib/format'
import type { AccGroup, AccLedger, Category, Party, Product, StockLocation, Unit } from '@/lib/types'

type Kind = MasterKind

// The agent's pointer finds each list's Add button by these (see agent/targets.ts).
const ADD_TARGET: Partial<Record<Kind, string>> = { customers: 'add-customer', suppliers: 'add-supplier', products: 'add-product' }

const KINDS: { value: Kind; label: string; singular: string; say: string }[] = [
  { value: 'products', label: 'Products', singular: 'product', say: 'new product Urea 45kg category fertilizer unit bag gst 5 percent sale price 270 purchase price 250' },
  { value: 'customers', label: 'Customers', singular: 'customer', say: 'new customer Ramesh Patil phone 9876543210 city Pune credit limit 20000' },
  { value: 'suppliers', label: 'Suppliers', singular: 'supplier', say: 'add supplier Sharma Traders gstin 27ABCDE1234F1Z5 city Nashik' },
  { value: 'locations', label: 'Stock locations', singular: 'stock location', say: 'add stock location Godown 2' },
  { value: 'categories', label: 'Categories', singular: 'category', say: 'new category Seeds' },
  { value: 'units', label: 'Units', singular: 'unit', say: 'new unit carton' },
  { value: 'groups', label: 'Account groups', singular: 'account group', say: 'new account group Misc Expenses under indirect expenses nature expenses' },
  { value: 'ledgers', label: 'Ledgers', singular: 'ledger', say: 'new ledger Shop Rent group indirect expenses opening balance 5000 dr' },
]

export function MastersTab({
  refreshKey,
  onChanged,
  kinds,
  title = 'Masters',
  query = '',
}: {
  refreshKey: number
  onChanged: () => void
  kinds?: Kind[]
  title?: string
  /** Pre-filled search (the AI agent's "find customer Rahul"). */
  query?: string
}) {
  const shownKinds = kinds ? KINDS.filter((k) => kinds.includes(k.value)) : KINDS
  const [kind, setKind] = useState<Kind>(shownKinds[0].value)
  const [q, setQ] = useState(query)
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => setQ(query), [query])
  const matches = (...fields: (string | null | undefined)[]) => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean)
    const hay = fields.filter(Boolean).join(' ').toLowerCase()
    return words.every((w) => hay.includes(w))
  }
  const searchable = kind === 'products' || kind === 'customers' || kind === 'suppliers'
  const [products, setProducts] = useState<Product[] | null>(null)
  const [parties, setParties] = useState<Party[] | null>(null)
  const [locations, setLocations] = useState<StockLocation[] | null>(null)
  const [categories, setCategories] = useState<Category[]>([])
  const [units, setUnits] = useState<Unit[]>([])
  const [groups, setGroups] = useState<AccGroup[]>([])
  const [ledgers, setLedgers] = useState<AccLedger[]>([])
  const [error, setError] = useState<string | null>(null)
  const [form, setForm] = useState<{ id: number; row: Record<string, unknown> } | 'add' | null>(null)
  const confirm = useConfirm()

  const load = useCallback(async () => {
    try {
      const [p, pa, l, c, u, g, led] = await Promise.all([
        api.products(true),
        api.parties(undefined, true),
        api.locations(true),
        api.categories(),
        api.units(),
        api.groups(),
        api.ledgers(true),
      ])
      setProducts(p)
      setParties(pa)
      setLocations(l)
      setCategories(c)
      setUnits(u)
      setGroups(g)
      setLedgers(led)
    } catch (err) {
      setError(errorText(err))
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load, refreshKey])

  const meta = KINDS.find((k) => k.value === kind)!
  const partyType = kind === 'customers' ? 'CUSTOMER' : 'SUPPLIER'
  const openAdd = () => setForm('add')
  const openEdit = (id: number, row: unknown) => setForm({ id, row: row as Record<string, unknown> })

  const remove = async (label: string, action: () => Promise<void>) => {
    const ok = await confirm({ title: `Delete ${label}?`, description: 'This cannot be undone.', confirmLabel: 'Delete', destructive: true })
    if (!ok) return
    try {
      await action()
      setError(null)
      onChanged()
      await load()
    } catch (err) {
      setError(errorText(err))
    }
  }

  const toggleActive = async (action: () => Promise<unknown>) => {
    try {
      await action()
      setError(null)
      onChanged()
      await load()
    } catch (err) {
      setError(errorText(err))
    }
  }

  const rowActions = (onEdit: () => void, onDelete: () => void, onToggle?: () => void, active = true, fixed = false) =>
    fixed ? (
      <div className="flex justify-end">
        <Badge variant="outline">Fixed</Badge>
      </div>
    ) : (
    <div className="flex justify-end gap-1">
      <Button variant="ghost" size="icon" className="size-10 sm:size-8" aria-label="Edit" onClick={onEdit}>
        <Pencil />
      </Button>
      {onToggle && (
        <Button variant="ghost" size="icon" className="size-10 sm:size-8" aria-label={active ? 'Deactivate' : 'Activate'} onClick={onToggle}>
          <Power className={active ? '' : 'text-muted-foreground'} />
        </Button>
      )}
      <Button variant="ghost" size="icon" className="size-10 sm:size-8" aria-label="Delete" onClick={onDelete}>
        <Trash2 className="text-destructive" />
      </Button>
    </div>
    )

  const loading = !products || !parties || !locations

  return (
    <div className="flex flex-col gap-4">
      <Card className="soft-shadow rounded-2xl">
        <CardHeader className="gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle className="text-base">{title}</CardTitle>
            <Button onClick={openAdd} data-agent-target={`add-record ${ADD_TARGET[kind] ?? ''}`.trim()}>
              <Plus /> Add {meta.singular}
            </Button>
          </div>
          <Tabs value={kind} onValueChange={(v) => { setKind(v as Kind); setError(null) }} className={shownKinds.length < 2 ? 'hidden' : undefined}>
            <TabsList className="h-auto w-full flex-wrap justify-start rounded-xl p-1">
              {shownKinds.map((k) => (
                <TabsTrigger key={k.value} value={k.value} className="px-3">
                  {k.label}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
          <p className="flex items-start gap-2 rounded-lg bg-accent/60 px-3 py-2 text-sm text-accent-foreground">
            <Mic className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
            <span>
              Or just say it with the assistant (mic button): <em>“{meta.say}”</em>. CounterTalk reads it back and saves after you say yes. You can also say “update {meta.singular} …”,
              “delete {meta.singular} …” or “deactivate {meta.singular} …”.
            </span>
          </p>
          {searchable && (
            <label className="relative block">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input data-agent-target="master-search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={`Search ${meta.label.toLowerCase()}`} aria-label={`Search ${meta.label.toLowerCase()}`} className="h-10 pl-9" />
            </label>
          )}
          {error && (
            <Alert variant="destructive">
              <AlertCircle />
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
        </CardHeader>
        <CardContent className="p-0">
          {loading ? (
            <Skeleton className="m-4 h-40" />
          ) : kind === 'products' ? (
            <Table>
              <TableHeader className="bg-muted/50">
                <TableRow>
                  <TableHead>Product</TableHead>
                  <TableHead className="hidden sm:table-cell">Category</TableHead>
                  <TableHead className="text-right">GST</TableHead>
                  <TableHead className="text-right">Sale</TableHead>
                  <TableHead className="hidden text-right sm:table-cell">Purchase</TableHead>
                  <TableHead className="text-right">Stock</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {products.filter((p) => matches(p.name, p.sku, p.category)).map((p) => (
                  <TableRow key={p.id} className={p.is_active ? '' : 'opacity-50'}>
                    <TableCell className="font-medium">
                      {p.name} {!p.is_active && <Badge variant="secondary">Inactive</Badge>}
                      <div className="text-xs font-normal text-muted-foreground">{p.sku}</div>
                    </TableCell>
                    <TableCell className="hidden text-muted-foreground sm:table-cell">{p.category}</TableCell>
                    <TableCell className="text-right tabular-nums">{qty(p.gst_rate)}%</TableCell>
                    <TableCell className="text-right tabular-nums">{moneyShort(p.sale_price)}</TableCell>
                    <TableCell className="hidden text-right tabular-nums sm:table-cell">{moneyShort(p.purchase_price)}</TableCell>
                    <TableCell className="text-right tabular-nums">
                      {qty(p.stock_qty)} <span className="text-xs text-muted-foreground">{p.unit}</span>
                    </TableCell>
                    <TableCell>
                      {rowActions(
                        () => openEdit(p.id, p),
                        () => void remove(p.name, () => api.deleteProduct(p.id)),
                        () => void toggleActive(() => api.updateProduct(p.id, { is_active: !p.is_active })),
                        p.is_active,
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : kind === 'customers' || kind === 'suppliers' ? (
            <Table>
              <TableHeader className="bg-muted/50">
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead className="hidden sm:table-cell">Mobile</TableHead>
                  <TableHead className="hidden sm:table-cell">City</TableHead>
                  <TableHead className="hidden md:table-cell">GSTIN</TableHead>
                  <TableHead className="text-right">Limit</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {parties
                  .filter((p) => p.party_type === partyType && matches(p.name, p.phone, p.city, p.gstin))
                  .map((p) => (
                    <TableRow key={p.id} className={p.is_active ? '' : 'opacity-50'}>
                      <TableCell className="font-medium">
                        {p.name} {!p.is_active && <Badge variant="secondary">Inactive</Badge>}
                      </TableCell>
                      <TableCell className="hidden sm:table-cell">{p.phone ?? '–'}</TableCell>
                      <TableCell className="hidden sm:table-cell">{p.city ?? '–'}</TableCell>
                      <TableCell className="hidden font-mono text-xs md:table-cell">{p.gstin ?? '–'}</TableCell>
                      <TableCell className="text-right tabular-nums">{p.credit_limit ? moneyShort(p.credit_limit) : '–'}</TableCell>
                      <TableCell>
                        {rowActions(
                          () => openEdit(p.id, p),
                          () => void remove(p.name, () => api.deleteParty(p.id)),
                          () => void toggleActive(() => api.updateParty(p.id, { is_active: !p.is_active })),
                          p.is_active,
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
              </TableBody>
            </Table>
          ) : kind === 'locations' ? (
            <Table>
              <TableHeader className="bg-muted/50">
                <TableRow>
                  <TableHead>Location</TableHead>
                  <TableHead>Defaults</TableHead>
                  <TableHead className="text-right">Stock</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {locations.map((l) => (
                  <TableRow key={l.id} className={l.is_active ? '' : 'opacity-50'}>
                    <TableCell className="font-medium">{l.name}</TableCell>
                    <TableCell className="space-x-1">
                      {l.default_purchase && <Badge variant="secondary">Purchase</Badge>}
                      {l.default_sales && <Badge variant="secondary">Sales</Badge>}
                      {!l.is_active && <Badge variant="outline">Inactive</Badge>}
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{qty(l.stock_qty)}</TableCell>
                    <TableCell>
                      {rowActions(
                        () => openEdit(l.id, l),
                        () => void remove(l.name, () => api.deleteLocation(l.id)),
                        () => void toggleActive(() => api.updateLocation(l.id, { name: l.name, is_active: !l.is_active })),
                        l.is_active,
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : kind === 'groups' ? (
            <Table>
              <TableHeader className="bg-muted/50">
                <TableRow>
                  <TableHead>Group</TableHead>
                  <TableHead className="hidden sm:table-cell">Under</TableHead>
                  <TableHead>Nature</TableHead>
                  <TableHead className="hidden text-right sm:table-cell">Ledgers</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {groups.map((g) => (
                  <TableRow key={g.id}>
                    <TableCell className="font-medium">{g.name}</TableCell>
                    <TableCell className="hidden text-muted-foreground sm:table-cell">{g.under_group_name ?? '–'}</TableCell>
                    <TableCell>{g.nature || '–'}</TableCell>
                    <TableCell className="hidden text-right tabular-nums sm:table-cell">{g.ledger_count}</TableCell>
                    <TableCell>
                      {rowActions(
                        () => openEdit(g.id, g),
                        () => void remove(g.name, () => api.deleteGroup(g.id)),
                        undefined,
                        true,
                        g.is_fixed,
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : kind === 'ledgers' ? (
            <Table>
              <TableHeader className="bg-muted/50">
                <TableRow>
                  <TableHead>Ledger</TableHead>
                  <TableHead className="hidden sm:table-cell">Group</TableHead>
                  <TableHead className="text-right">Opening</TableHead>
                  <TableHead className="hidden md:table-cell">Bank / GSTIN</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {ledgers.map((l) => (
                  <TableRow key={l.id} className={l.is_active ? '' : 'opacity-50'}>
                    <TableCell className="font-medium">
                      {l.name} {!l.is_active && <Badge variant="secondary">Inactive</Badge>}
                    </TableCell>
                    <TableCell className="hidden text-muted-foreground sm:table-cell">{l.group_name}</TableCell>
                    <TableCell className="text-right tabular-nums">
                      {moneyShort(l.opening_balance)} <span className="text-xs text-muted-foreground">{l.dr_cr_type}</span>
                    </TableCell>
                    <TableCell className="hidden font-mono text-xs md:table-cell">{l.account_no ? `${l.bank_name ?? ''} ${l.account_no}` : (l.gstin ?? '–')}</TableCell>
                    <TableCell>
                      {l.is_fixed ? (
                        <div className="flex justify-end gap-1">
                          <Button variant="ghost" size="icon" className="size-10 sm:size-8" aria-label="Edit" onClick={() => openEdit(l.id, l)}>
                            <Pencil />
                          </Button>
                          <Badge variant="outline">Fixed</Badge>
                        </div>
                      ) : (
                        rowActions(
                          () => openEdit(l.id, l),
                          () => void remove(l.name, () => api.deleteLedger(l.id)),
                          () => void toggleActive(() => api.updateLedger(l.id, { is_active: !l.is_active })),
                          l.is_active,
                        )
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Table>
              <TableHeader className="bg-muted/50">
                <TableRow>
                  <TableHead>{kind === 'categories' ? 'Category' : 'Unit'}</TableHead>
                  <TableHead className="text-right">Products</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {(kind === 'categories' ? categories : units).map((row) => (
                  <TableRow key={row.id}>
                    <TableCell className="font-medium">{row.name}</TableCell>
                    <TableCell className="text-right tabular-nums">{row.product_count}</TableCell>
                    <TableCell>
                      {rowActions(
                        () => openEdit(row.id, row),
                        () => void remove(row.name, () => (kind === 'categories' ? api.deleteCategory(row.id) : api.deleteUnit(row.id))),
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {form && (
        <MasterFormDialog
          kind={kind}
          edit={form === 'add' ? undefined : form}
          onClose={() => setForm(null)}
          onSaved={() => {
            setForm(null)
            setError(null)
            onChanged()
            void load()
          }}
        />
      )}
    </div>
  )
}
