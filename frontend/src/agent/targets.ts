import { titleOf, type RouteId } from '@/lib/routes'

/**
 * Every UI element the AI agent's pointer may point at. Elements opt in with
 * `data-agent-target="<id>"` (several ids may share one element, space-separated), so the pointer never
 * depends on CSS classes, DOM position or screen coordinates. Mirrors TARGETS in backend/app/agent/schemas.py.
 *
 * `done` is how Guided mode knows the user finished a step on that element:
 *  - click:  the user clicked it.
 *  - value:  the element's `data-agent-value` became a new non-empty value (a picker was chosen).
 *  - input:  the user typed into it (and paused, or left the field).
 *  - manual: only the Next button moves on.
 */
export type Completion = 'click' | 'value' | 'input' | 'manual'

const NAV_ROUTES = [
  'dashboard', 'customers', 'invoices', 'suppliers', 'bills', 'receipts', 'items', 'ledgers', 'groups', 'saved', 'setup', 'settings', 'reports', 'agent',
] as const satisfies readonly RouteId[]

const BASE = {
  // bill screen
  'create-invoice': { label: 'New bill', done: 'click' },
  'bill-type': { label: 'the Sales / Purchase switch', done: 'click' },
  'customer-select': { label: 'the Customer field', done: 'value' },
  'supplier-select': { label: 'the Supplier field', done: 'value' },
  'party-select': { label: 'the customer / supplier field', done: 'value' },
  'location-select': { label: 'the stock location', done: 'value' },
  'tax-type': { label: 'the tax type', done: 'value' },
  'add-item': { label: 'Add item', done: 'click' },
  'product-select': { label: 'the Product field', done: 'value' },
  'quantity-input': { label: 'the Quantity field', done: 'input' },
  'rate-input': { label: 'the Rate field', done: 'input' },
  'add-to-bill': { label: 'Add to bill', done: 'click' },
  charges: { label: 'Freight, discount & payment', done: 'click' },
  payment: { label: 'the payment section', done: 'manual' },
  'save-invoice': { label: 'Save bill', done: 'click' },
  'voice-panel': { label: 'the voice panel', done: 'manual' },
  // lists and the add / edit form
  'add-customer': { label: 'Add customer', done: 'click' },
  'add-supplier': { label: 'Add supplier', done: 'click' },
  'add-product': { label: 'Add product', done: 'click' },
  'add-record': { label: 'the Add button', done: 'click' },
  'master-search': { label: 'the search box', done: 'input' },
  'master-name': { label: 'the Name field', done: 'input' },
  'master-save': { label: 'Save', done: 'click' },
  // Udhaar
  'receipt-direction': { label: 'Received / Paid', done: 'manual' },
  'receipt-party': { label: 'the party', done: 'value' },
  'receipt-amount': { label: 'the amount', done: 'input' },
  'receipt-mode': { label: 'Cash / UPI / Bank', done: 'manual' },
  'receipt-save': { label: 'Save', done: 'click' },
  // Reports
  'report-kind': { label: 'Sales / Purchase', done: 'manual' },
  'report-period': { label: 'the period', done: 'value' },
} as const satisfies Record<string, { label: string; done: Completion }>

type NavTarget = `nav-${(typeof NAV_ROUTES)[number]}`
export type GuideTarget = keyof typeof BASE | NavTarget

export const GUIDE_TARGETS = [...Object.keys(BASE), ...NAV_ROUTES.map((r) => `nav-${r}`)] as [GuideTarget, ...GuideTarget[]]

export function targetLabel(t: GuideTarget): string {
  if (t.startsWith('nav-')) return `${titleOf(t.slice(4) as RouteId)} in the sidebar`
  return BASE[t as keyof typeof BASE].label
}

export function defaultCompletion(t: GuideTarget): Completion {
  return t.startsWith('nav-') ? 'click' : BASE[t as keyof typeof BASE].done
}

export const targetSelector = (t: GuideTarget) => `[data-agent-target~="${CSS.escape(t)}"]`

/** Present, laid out, and not behind a modal (Radix marks everything outside an open dialog aria-hidden). */
export function isAvailable(el: Element): boolean {
  if (!el.isConnected || el.closest('[aria-hidden="true"], [inert]')) return false
  const r = el.getBoundingClientRect()
  return r.width > 0 && r.height > 0
}

/** The first usable element for a target (some targets render twice, e.g. desktop and mobile variants). */
export function findTarget(t: GuideTarget): HTMLElement | null {
  for (const el of document.querySelectorAll<HTMLElement>(targetSelector(t))) if (isAvailable(el)) return el
  return null
}

/** Waits for a target to render (after a navigation or a dialog opening). Resolves null on timeout. */
export function waitForTarget(t: GuideTarget, timeoutMs = 3000): Promise<HTMLElement | null> {
  const now = findTarget(t)
  if (now || timeoutMs <= 0) return Promise.resolve(now)
  return new Promise((resolve) => {
    const finish = (el: HTMLElement | null) => {
      mo.disconnect()
      window.clearTimeout(timer)
      resolve(el)
    }
    const mo = new MutationObserver(() => {
      const el = findTarget(t)
      if (el) finish(el)
    })
    mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-agent-target', 'aria-hidden', 'hidden', 'class'] })
    const timer = window.setTimeout(() => finish(findTarget(t)), timeoutMs)
  })
}

export const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
