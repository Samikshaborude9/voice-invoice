import { z } from 'zod'
import { GUIDE_TARGETS } from '@/agent/targets'
import type { RouteId } from './routes'

/**
 * The AI agent's reply, validated before anything runs. Mirrors backend/app/agent/schemas.py.
 * Only these action shapes are executable; anything else fails parsing and is shown as an error.
 */
const ROUTE_IDS = [
  'dashboard', 'customers', 'invoices', 'suppliers', 'bills', 'receipts', 'items', 'ledgers', 'groups', 'saved',
  'setup', 'settings', 'reports', 'agent',
] as const satisfies readonly RouteId[]


export const REPORT_PERIODS = ['today', 'this_month', 'last_month', 'this_fy', 'custom'] as const
export type ReportPeriod = (typeof REPORT_PERIODS)[number]

const isoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/)

export const AgentActionSchema = z.discriminatedUnion('type', [
  z.object({ type: z.literal('navigate'), route: z.enum(ROUTE_IDS) }),
  z.object({ type: z.literal('open_create_invoice_form'), bill_type: z.enum(['SALES', 'PURCHASE']) }),
  z.object({
    type: z.literal('open_report'),
    kind: z.enum(['sales', 'purchase']),
    period: z.enum(REPORT_PERIODS),
    from: isoDate.nullish(),
    to: isoDate.nullish(),
  }),
  z.object({ type: z.literal('highlight'), target: z.enum(GUIDE_TARGETS), note: z.string().max(200).nullish() }),
  z.object({ type: z.literal('search_records'), route: z.enum(['customers', 'suppliers', 'items', 'saved']), query: z.string().min(1).max(80) }),
])
export type AgentAction = z.infer<typeof AgentActionSchema>

/** One step of an on-screen walkthrough. Unknown targets fail validation, so the pointer can't be aimed at arbitrary DOM. */
export const GuidanceStepSchema = z.object({
  id: z.string().min(1).max(40),
  target: z.enum(GUIDE_TARGETS),
  instruction: z.string().min(1).max(200),
  waitForUserAction: z.boolean().default(true),
  completion: z.enum(['click', 'value', 'input', 'manual']).nullish(),
  route: z.enum(ROUTE_IDS).nullish(),
})
export type GuidanceStep = z.infer<typeof GuidanceStepSchema>

export const GuidanceSchema = z
  .object({
    enabled: z.boolean(),
    workflow: z.string().max(40).nullish(),
    title: z.string().max(80).nullish(),
    steps: z.array(GuidanceStepSchema).max(12),
  })
  .refine((g) => !g.enabled || g.steps.length > 0, 'Guidance needs at least one step')
  .refine((g) => new Set(g.steps.map((s) => s.id)).size === g.steps.length, 'Guidance step ids must be unique')
export type Guidance = z.infer<typeof GuidanceSchema>

export const AgentResponseSchema = z.object({
  message: z.string(),
  intent: z.string(),
  actions: z.array(AgentActionSchema).max(8),
  requires_confirmation: z.boolean(),
  guidance: GuidanceSchema.nullish(),
  suggestions: z.array(z.string()).max(5),
  sources: z.array(z.string()).optional(),
  parser: z.enum(['rules', 'llm', 'none']).optional(),
})
export type AgentResponse = z.infer<typeof AgentResponseSchema>

export interface AgentRequest {
  message: string
  language: 'auto' | 'en' | 'hi' | 'mr'
  history: { role: 'user' | 'agent'; text: string }[]
  context: { route?: string; invoice_id?: string; bill_type?: string; item_count?: number }
}

export interface ReportFilter {
  kind: 'sales' | 'purchase'
  period: ReportPeriod
  from?: string | null
  to?: string | null
}

export interface ReportSummary {
  kind: 'sales' | 'purchase'
  from: string
  to: string
  gross: number
  returns: number
  net: number
  bill_count: number
  return_count: number
  days: { date: string; total: number }[]
  bills: { id: string; bill_number: string | null; bill_type: string; party_name: string | null; bill_date: string; grand_total: number; item_count: number }[]
}
