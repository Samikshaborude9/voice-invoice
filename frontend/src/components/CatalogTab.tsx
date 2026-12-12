import { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, Boxes, Search } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { moneyShort, qty } from '@/lib/format'
import type { Batch, Product, StockLocation } from '@/lib/types'

export function CatalogTab({ refreshKey, locations }: { refreshKey: number; locations: StockLocation[] }) {
  const [products, setProducts] = useState<Product[] | null>(null)
  const [open, setOpen] = useState<{ product: Product; batches: Batch[] } | null>(null)

  const [query, setQuery] = useState('')
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase()
    return (products ?? []).filter((p) => !q || p.name.toLowerCase().includes(q) || p.category.toLowerCase().includes(q))
  }, [products, query])
  const lowCount = (products ?? []).filter((p) => p.stock_qty <= p.reorder_level).length

  useEffect(() => {
    api.products().then(setProducts).catch(() => setProducts([]))
  }, [refreshKey])

  return (
    <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
      <Card className="soft-shadow rounded-2xl">
        <CardHeader className="gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle className="flex items-center gap-2 text-base">
              <Boxes className="h-4 w-4 text-primary" /> Products & stock
            </CardTitle>
            {products && (
              <>
                <Badge variant="secondary">{products.length} items</Badge>
                {lowCount > 0 && (
                  <Badge variant="destructive" className="gap-1">
                    <AlertTriangle className="h-3 w-3" /> {lowCount} low
                  </Badge>
                )}
              </>
            )}
          </div>
          <div className="relative">
            <Search className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search products or category" aria-label="Search products" className="h-10 pl-9" />
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {!products ? (
            <Skeleton className="m-4 h-40" />
          ) : (
            <Table>
              <TableHeader className="bg-muted/50">
                <TableRow>
                  <TableHead>Product</TableHead>
                  <TableHead className="hidden sm:table-cell">Category</TableHead>
                  <TableHead className="text-right">GST</TableHead>
                  <TableHead className="text-right">Sale</TableHead>
                  <TableHead className="hidden text-right sm:table-cell">Purchase</TableHead>
                  <TableHead className="text-right">Stock</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {shown.map((p) => {
                  const low = p.stock_qty <= p.reorder_level
                  return (
                    <TableRow
                      key={p.id}
                      tabIndex={0}
                      className="cursor-pointer hover:bg-accent/50"
                      onClick={async () => setOpen({ product: p, batches: await api.batches(p.id) })}
                      onKeyDown={async (e) => e.key === 'Enter' && setOpen({ product: p, batches: await api.batches(p.id) })}
                    >
                      <TableCell className="font-medium">{p.name}</TableCell>
                      <TableCell className="hidden text-muted-foreground sm:table-cell">{p.category}</TableCell>
                      <TableCell className="text-right tabular-nums">{qty(p.gst_rate)}%</TableCell>
                      <TableCell className="text-right tabular-nums">{moneyShort(p.sale_price)}</TableCell>
                      <TableCell className="hidden text-right tabular-nums sm:table-cell">{moneyShort(p.purchase_price)}</TableCell>
                      <TableCell className="text-right tabular-nums">
                        {low ? (
                          <Badge variant="destructive" className="mr-2">Low</Badge>
                        ) : (
                          <span className="mr-2 inline-block h-2 w-2 rounded-full bg-emerald-500" aria-label="In stock" />
                        )}
                        {qty(p.stock_qty)} <span className="text-xs text-muted-foreground">{p.unit}</span>
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <div className="flex flex-col gap-4">
        <Card className="soft-shadow rounded-2xl">
          <CardHeader>
            <CardTitle className="text-base">Stock by location</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <ul className="divide-y">
              {locations.map((l) => (
                <li key={l.id} className="flex items-center gap-3 px-4 py-2.5 text-sm hover:bg-accent/40">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent text-xs font-bold text-primary">
                    {l.name.trim().charAt(0).toUpperCase()}
                  </span>
                  <span className="flex-1 font-medium">
                    {l.name}
                    <span className="ml-2 space-x-1">
                      {l.default_sales && <Badge variant="secondary">Sales</Badge>}
                      {l.default_purchase && <Badge variant="secondary">Purchase</Badge>}
                    </span>
                  </span>
                  <span className="text-right tabular-nums">{qty(l.stock_qty)}</span>
                </li>
              ))}
            </ul>
            <p className="px-4 py-3 text-xs text-muted-foreground">Add or change locations in the Masters tab. Each bill takes stock from the location chosen on it.</p>
          </CardContent>
        </Card>
      </div>
      <Dialog open={!!open} onOpenChange={(v) => !v && setOpen(null)}>
        <DialogContent className="sm:max-w-xl">
          {open && (
            <>
              <DialogHeader>
                <DialogTitle>{open.product.name} · batches</DialogTitle>
                <p className="text-sm text-muted-foreground">Sales use the earliest-expiry batch first (FEFO). Expired batches are never sold.</p>
              </DialogHeader>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Batch</TableHead>
                    <TableHead>Expiry</TableHead>
                    <TableHead className="text-right">MRP</TableHead>
                    <TableHead className="text-right">Cost</TableHead>
                    <TableHead className="text-right">Stock</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {open.batches.map((b) => (
                    <TableRow key={b.id}>
                      <TableCell className="font-mono text-xs">{b.batch_no}</TableCell>
                      <TableCell>
                        {b.exp_date.startsWith('2099') ? '–' : `${b.exp_date.slice(5, 7)}/${b.exp_date.slice(0, 4)}`}
                        {b.expired && <Badge variant="destructive" className="ml-2">Expired</Badge>}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{moneyShort(b.mrp)}</TableCell>
                      <TableCell className="text-right tabular-nums">{moneyShort(b.purchase_rate)}</TableCell>
                      <TableCell className="text-right tabular-nums">{qty(b.on_hand)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
