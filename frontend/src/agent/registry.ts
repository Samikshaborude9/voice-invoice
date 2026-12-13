import type { AgentAction, Guidance, ReportFilter } from '@/lib/agentTypes'
import { IDS, titleOf, type RouteId } from '@/lib/routes'
import type { Invoice } from '@/lib/types'
import { targetLabel, type GuideTarget } from './targets'

/**
 * The AI agent's action registry: the ONLY things the agent can do in the UI.
 * Each handler goes through the app's own navigation, state and API calls (never raw DOM edits,
 * never eval). Business writes are not here: anything that changes records must ask first.
 */
export interface AgentContext {
  navigate: (route: RouteId) => void
  invoice: () => Invoice | null
  startNewBill: (billType: 'SALES' | 'PURCHASE') => Promise<void>
  openReport: (filter: ReportFilter) => void
  search: (route: 'customers' | 'suppliers' | 'items' | 'saved', query: string) => void
  /** Agent Action mode: show the smart pointer on a control. Resolves false if it isn't on screen. */
  point: (target: GuideTarget, note: string, opts?: { holdMs?: number; waitMs?: number }) => Promise<boolean>
  /** Guided mode: start a step-by-step walkthrough (the user does every click). */
  startGuidance: (g: Guidance) => void
  stopGuidance: () => void
}

export interface ActionResult {
  ok: boolean
  /** Status line shown in the conversation. */
  note: string
  /** Set when the action needs the user's OK before going further (e.g. replacing a draft). */
  confirm?: { prompt: string; run: () => Promise<ActionResult> }
}

type Handler<T extends AgentAction['type']> = (action: Extract<AgentAction, { type: T }>, ctx: AgentContext) => Promise<ActionResult>

/** Shows the pointer on the sidebar link the agent is about to use (skipped when the sidebar is hidden). */
async function pointAtNav(route: RouteId, ctx: AgentContext) {
  const shown = await ctx.point(`nav-${route}` as GuideTarget, `Opening ${titleOf(route)}…`, { holdMs: 900, waitMs: 0 })
  if (shown) await new Promise((r) => setTimeout(r, 650))
}

const handlers: { [K in AgentAction['type']]: Handler<K> } = {
  navigate: async ({ route }, ctx) => {
    if (!IDS.has(route)) return { ok: false, note: "That page isn't available." }
    await pointAtNav(route, ctx)
    ctx.navigate(route)
    return { ok: true, note: `Navigating to ${titleOf(route)}…` }
  },

  open_create_invoice_form: async ({ bill_type }, ctx) => {
    const route: RouteId = bill_type === 'PURCHASE' ? 'bills' : 'invoices'
    const label = bill_type === 'PURCHASE' ? 'purchase bill' : 'sales invoice'
    await pointAtNav(route, ctx)
    ctx.navigate(route)
    const inv = ctx.invoice()
    if (!inv || inv.status !== 'DRAFT') {
      void ctx.point('create-invoice', `Starting a new ${label}…`, { holdMs: 1600 })
      await ctx.startNewBill(bill_type)
      return { ok: true, note: `Opened a new ${label}.` }
    }
    // An empty draft is switched to the right kind by the bill screen itself when the route changes.
    if (inv.items.length === 0) return { ok: true, note: `Opened a ${label}.` }
    // A draft with items is never discarded silently: keep it and offer a fresh one.
    const kind = inv.bill_type.startsWith('PURCHASE') ? 'purchase bill' : 'sales invoice'
    return {
      ok: true,
      note: `Your unsaved ${kind} with ${inv.items.length} item${inv.items.length === 1 ? '' : 's'} is still open. I kept it.`,
      confirm: {
        prompt: `Start a new ${label} instead? The current draft will not be saved.`,
        run: async () => {
          await ctx.startNewBill(bill_type)
          return { ok: true, note: `Started a new ${label}.` }
        },
      },
    }
  },

  open_report: async ({ kind, period, from, to }, ctx) => {
    ctx.openReport({ kind, period, from, to })
    return { ok: true, note: `Opening the ${kind} report…` }
  },

  highlight: async ({ target, note }, ctx) => {
    const text = note || `Look here: ${targetLabel(target)}.`
    const found = await ctx.point(target, text, { holdMs: 7000 })
    if (!found) return { ok: false, note: `I couldn't find ${targetLabel(target)} on this screen.` }
    return { ok: true, note: text }
  },

  search_records: async ({ route, query }, ctx) => {
    ctx.search(route, query)
    return { ok: true, note: `Showing ${titleOf(route)} matching “${query}”.` }
  },
}

export async function runAction(action: AgentAction, ctx: AgentContext): Promise<ActionResult> {
  const handler = handlers[action.type] as Handler<typeof action.type> | undefined
  if (!handler) return { ok: false, note: 'That action is not allowed.' }
  try {
    return await handler(action as never, ctx)
  } catch (e) {
    return { ok: false, note: e instanceof Error ? `That didn't work: ${e.message}` : "That didn't work." }
  }
}

/** Human-readable status shown while an action runs. */
export function actionStatus(action: AgentAction): string {
  switch (action.type) {
    case 'navigate':
      return `Navigating to ${titleOf(action.route)}…`
    case 'open_create_invoice_form':
      return action.bill_type === 'PURCHASE' ? 'Opening a purchase bill…' : 'Opening a sales invoice…'
    case 'open_report':
      return 'Opening Reports…'
    case 'highlight':
      return 'Pointing to the field…'
    case 'search_records':
      return 'Searching…'
  }
}
