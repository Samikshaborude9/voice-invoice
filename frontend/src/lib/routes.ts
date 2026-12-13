import { useCallback, useEffect, useState } from 'react'
import {
  BarChart3, BookOpen, Bot, Boxes, FileText, History, Landmark, Layers, LayoutDashboard, ReceiptText, Settings, Settings2,
  ShoppingCart, Truck, Undo2, Users, type LucideIcon,
} from 'lucide-react'

export type RouteId =
  | 'dashboard' | 'customers' | 'invoices' | 'suppliers' | 'bills' | 'receipts' | 'items' | 'ledgers' | 'groups' | 'saved' | 'setup'
  | 'settings' | 'reports' | 'agent'

export interface NavItem {
  id: RouteId | `soon:${string}`
  label: string
  icon: LucideIcon
  hint: string // one-line meaning, shown on dashboard tiles and in search
}

export const NAV: { heading: string; items: NavItem[] }[] = [
  {
    heading: 'Overview',
    items: [
      { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, hint: 'Your business at a glance.' },
      { id: 'agent', label: 'AI Agent', icon: Bot, hint: 'Ask how anything works, or tell it what to do.' },
    ],
  },
  {
    heading: 'Sales',
    items: [
      { id: 'customers', label: 'Customers', icon: Users, hint: 'Everyone you bill.' },
      { id: 'invoices', label: 'Invoices', icon: ReceiptText, hint: 'Money you have asked for.' },
      { id: 'soon:quotes', label: 'Quotes', icon: FileText, hint: 'A price before anybody owes anything.' },
      { id: 'soon:credit-notes', label: 'Credit notes', icon: Undo2, hint: 'Money given back to a customer.' },
    ],
  },
  {
    heading: 'Purchases',
    items: [
      { id: 'suppliers', label: 'Suppliers', icon: Truck, hint: 'Everyone who bills you.' },
      { id: 'bills', label: 'Bills', icon: ShoppingCart, hint: 'Stock and expenses you have bought.' },
      { id: 'soon:debit-notes', label: 'Debit notes', icon: Undo2, hint: 'Money a supplier is giving back.' },
    ],
  },
  { heading: 'Banking', items: [{ id: 'receipts', label: 'Udhaar', icon: Landmark, hint: 'Money received and paid, and who owes what.' }] },
  {
    heading: 'Accounting',
    items: [
      { id: 'items', label: 'Items & stock', icon: Boxes, hint: 'What you sell, and how much is on hand.' },
      { id: 'ledgers', label: 'Ledgers', icon: BookOpen, hint: 'Every account you keep.' },
      { id: 'groups', label: 'Account groups', icon: Layers, hint: 'How ledgers are organised.' },
      { id: 'saved', label: 'Saved bills', icon: History, hint: 'Every finished invoice and bill, with returns.' },
      { id: 'soon:journals', label: 'Journals', icon: BookOpen, hint: 'Manual accounting entries.' },
    ],
  },
  { heading: 'Reports', items: [{ id: 'reports', label: 'Reports', icon: BarChart3, hint: 'Sales and purchases for any period.' }] },
  {
    heading: 'Management',
    items: [
      { id: 'setup', label: 'Item setup', icon: Settings2, hint: 'Stock locations, categories and units.' },
      { id: 'settings', label: 'Settings', icon: Settings, hint: 'Business details and WhatsApp.' },
    ],
  },
]

export const IDS = new Set<string>(NAV.flatMap((g) => g.items.map((i) => i.id)).filter((id) => !id.startsWith('soon:')))

function read(): RouteId {
  const h = window.location.hash.replace(/^#\/?/, '')
  return (IDS.has(h) ? h : 'dashboard') as RouteId
}

export function useRoute(): [RouteId, (r: RouteId) => void] {
  const [route, setRoute] = useState<RouteId>(read)
  useEffect(() => {
    const on = () => setRoute(read())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const go = useCallback((r: RouteId) => {
    window.location.hash = `/${r}`
  }, [])
  return [route, go]
}

export const titleOf = (id: RouteId) => NAV.flatMap((g) => g.items).find((i) => i.id === id)?.label ?? 'Dashboard'
