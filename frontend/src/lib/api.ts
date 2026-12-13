import type {
  AccGroup,
  AccLedger,
  Batch,
  Category,
  Invoice,
  InvoiceSummary,
  ItemInput,
  Lang,
  Outstanding,
  Party,
  PartyBalance,
  PartyInput,
  Product,
  ProductInput,
  RateType,
  Receipt,
  ReceiptInput,
  StockLocation,
  StockRow,
  TaxType,
  Unit,
  VoiceReply,
} from './types'
import type { AgentRequest, ReportSummary } from './agentTypes'

const BASE = (import.meta.env.VITE_API_URL ?? 'https://backend-sigma-sable-68.vercel.app').replace(/\/$/, '')
const KEY = import.meta.env.VITE_API_KEY ?? ''
export const TOKEN_KEY = 'vb.token'
export const LOGOUT_EVENT = 'vb:logout'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${BASE}/api/v1${path}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(KEY ? { 'X-API-Key': KEY } : {}),
        ...(localStorage.getItem(TOKEN_KEY) ? { Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY)}` } : {}),
        ...init.headers,
      },
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check that the backend is running.')
  }
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* keep statusText */
    }
    // An expired / rejected login token: drop it so the app shows the sign-in page.
    if (res.status === 401 && localStorage.getItem(TOKEN_KEY) && !path.startsWith('/auth/')) window.dispatchEvent(new Event(LOGOUT_EVENT))
    throw new ApiError(res.status, detail)
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T)
}

export interface AuthUser {
  id: string
  email: string
  name: string
}
export interface AuthResult {
  access_token: string
  user: AuthUser
}
export interface AuthConfig {
  google_client_id: string | null
  allow_signup: boolean
}

export interface DashCard {
  month: number
  year: number
  change_pct: number | null
}
export interface Dashboard {
  firm_name: string
  period: { from: string; to: string; fy_from: string; compare_from: string; compare_to: string }
  revenue: DashCard
  purchases: DashCard
  net: DashCard
  new_customers: { month: number; year: number; change: number }
  checklist: { key: string; title: string; hint: string; done: boolean; action: string; route: string }[]
  top_debtors: { name: string; amount: number }[]
}
export type Granularity = 'day' | 'week' | 'month'
export interface Analytics {
  from: string
  to: string
  granularity: Granularity
  trend: { bucket: string; sales: number; purchases: number; net: number }[]
  top_items: { name: string; amount: number }[]
  top_customers: { name: string; amount: number }[]
  payment_mix: { cash: number; bank: number; credit: number }
  cash_flow: { bucket: string; received: number; paid: number }[]
  low_stock: { name: string; stock: number; unit: string; reorder_level: number }[]
  aging: { label: string; amount: number }[]
}
export interface Firm {
  firm_name: string
  gstin: string | null
  state_code: string
  address: string | null
  phone: string | null
  email: string | null
}

/** Server-side speech-to-text (used when the browser has no Web Speech API). */
async function transcribeBlob(blob: Blob): Promise<string> {
  const token = localStorage.getItem(TOKEN_KEY)
  const res = await fetch(`${BASE}/api/v1/transcribe`, {
    method: 'POST',
    headers: {
      'Content-Type': blob.type || 'audio/webm',
      ...(KEY ? { 'X-API-Key': KEY } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: blob,
  })
  if (!res.ok) throw new ApiError(res.status, 'Transcription failed')
  return ((await res.json()) as { text: string }).text
}

/** The assistant's reply as natural speech (mp3). Throws ApiError(503) when the server has no TTS set up. */
async function ttsAudio(text: string, lang: 'en' | 'hi' | 'mr'): Promise<Blob> {
  const token = localStorage.getItem(TOKEN_KEY)
  const res = await fetch(`${BASE}/api/v1/tts`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(KEY ? { 'X-API-Key': KEY } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ text: text.slice(0, 1500), lang }),
  })
  if (!res.ok) throw new ApiError(res.status, 'Speech failed')
  return res.blob()
}

export interface VoiceMetrics {
  days: number
  commands: number
  understood_pct: number | null
  voice_pct: number | null
  rules_pct: number | null
  bills_timed: number
  median_seconds_per_bill: number | null
}

export const api = {
  transcribe: transcribeBlob,
  tts: ttsAudio,
  voiceMetrics: () => request<VoiceMetrics>('/dashboard/voice-metrics'),
  dashboard: () => request<Dashboard>('/dashboard/summary'),
  analytics: (p: { from: string; to: string; granularity: Granularity }) =>
    request<Analytics>(`/dashboard/analytics?from=${p.from}&to=${p.to}&granularity=${p.granularity}`),
  ask: (text: string) => request<{ matched: boolean; answer: string }>('/assistant/ask', { method: 'POST', body: JSON.stringify({ text }) }),
  /** AI agent: returns unvalidated JSON; callers parse it with AgentResponseSchema before acting. */
  agentChat: (body: AgentRequest) => request<unknown>('/agent/chat', { method: 'POST', body: JSON.stringify(body) }),
  reportSummary: (p: { kind: 'sales' | 'purchase'; from: string; to: string }) =>
    request<ReportSummary>(`/reports/summary?kind=${p.kind}&from=${p.from}&to=${p.to}`),
  firm: () => request<Firm>('/firm'),
  updateFirm: (body: Partial<Firm>) => request<Firm>('/firm', { method: 'PATCH', body: JSON.stringify(body) }),
  authConfig: () => request<AuthConfig>('/auth/config'),
  signup: (body: { email: string; password: string; name: string }) =>
    request<AuthResult>('/auth/signup', { method: 'POST', body: JSON.stringify(body) }),
  login: (body: { email: string; password: string }) =>
    request<AuthResult>('/auth/login', { method: 'POST', body: JSON.stringify(body) }),
  googleLogin: (credential: string) =>
    request<AuthResult>('/auth/google', { method: 'POST', body: JSON.stringify({ credential }) }),
  me: () => request<AuthUser>('/auth/me'),
  createInvoice: (bill_type: 'SALES' | 'PURCHASE', language: Lang) =>
    request<Invoice>('/invoices', { method: 'POST', body: JSON.stringify({ bill_type, language }) }),
  getInvoice: (id: string) => request<Invoice>(`/invoices/${id}`),
  patchInvoice: (
    id: string,
    body: {
      bill_type?: 'SALES' | 'PURCHASE'
      party_id?: number | null
      language?: Lang
      tax_type?: TaxType
      rate_type?: RateType
      pay_mode?: 'CASH' | 'CREDIT'
      location_id?: number
      freight?: number
      postage?: number
      gross_bill_discount?: number
      cash_paid?: number
      bank_paid?: number
      bank_mode?: string
      supplier_bill_no?: string
      vehicle?: string
      narration?: string
    },
  ) =>
    request<Invoice>(`/invoices/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  say: (id: string, text: string, source: 'voice' | 'typed', language: Lang) =>
    request<VoiceReply>(`/invoices/${id}/voice`, { method: 'POST', body: JSON.stringify({ text, source, language }) }),
  addItem: (id: string, body: ItemInput, language: Lang) =>
    request<VoiceReply>(`/invoices/${id}/items`, { method: 'POST', body: JSON.stringify({ ...body, language: language === 'auto' ? 'en' : language }) }),
  editItem: (id: string, itemId: string, body: Partial<Omit<ItemInput, 'product_id'>>, language: Lang) =>
    request<VoiceReply>(`/invoices/${id}/items/${itemId}`, { method: 'PATCH', body: JSON.stringify({ ...body, language: language === 'auto' ? 'en' : language }) }),
  removeItem: (id: string, itemId: string, language: Lang) =>
    request<VoiceReply>(`/invoices/${id}/items/${itemId}?language=${language === 'auto' ? 'en' : language}`, { method: 'DELETE' }),
  listInvoices: () => request<InvoiceSummary[]>('/invoices?status=SAVED&limit=100'),
  startReturn: (source_invoice_id: string) =>
    request<Invoice>('/invoices/return', { method: 'POST', body: JSON.stringify({ source_invoice_id }) }),
  batches: (productId: number) => request<Batch[]>(`/products/${productId}/batches`),
  outstanding: (partyId: number) => request<Outstanding>(`/parties/${partyId}/outstanding`),
  receipts: (partyId?: number) => request<Receipt[]>(`/receipts${partyId ? `?party_id=${partyId}` : ''}`),
  createReceipt: (body: ReceiptInput) =>
    request<{ receipt: Receipt; outstanding: number; advance: number }>('/receipts', { method: 'POST', body: JSON.stringify(body) }),
  reverseReceipt: (id: string) => request<Receipt>(`/receipts/${id}/reverse`, { method: 'POST' }),
  partyBalances: () => request<PartyBalance[]>('/party-balances'),
  products: (includeInactive = false) => request<Product[]>(`/products${includeInactive ? '?include_inactive=true' : ''}`),
  parties: (type?: 'CUSTOMER' | 'SUPPLIER', includeInactive = false) => {
    const q = [type ? `type=${type}` : '', includeInactive ? 'include_inactive=true' : ''].filter(Boolean).join('&')
    return request<Party[]>(`/parties${q ? `?${q}` : ''}`)
  },

  // ---- masters
  createProduct: (body: ProductInput) => request<Product>('/products', { method: 'POST', body: JSON.stringify(body) }),
  updateProduct: (id: number, body: Partial<ProductInput> & { is_active?: boolean }) =>
    request<Product>(`/products/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteProduct: (id: number) => request<void>(`/products/${id}`, { method: 'DELETE' }),
  createParty: (body: PartyInput) => request<Party>('/parties', { method: 'POST', body: JSON.stringify(body) }),
  updateParty: (id: number, body: Partial<PartyInput> & { is_active?: boolean }) =>
    request<Party>(`/parties/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteParty: (id: number) => request<void>(`/parties/${id}`, { method: 'DELETE' }),
  locations: (includeInactive = false) =>
    request<StockLocation[]>(`/stock-locations${includeInactive ? '?include_inactive=true' : ''}`),
  createLocation: (body: { name: string; default_purchase?: boolean; default_sales?: boolean }) =>
    request<StockLocation>('/stock-locations', { method: 'POST', body: JSON.stringify(body) }),
  updateLocation: (id: number, body: { name: string; default_purchase?: boolean; default_sales?: boolean; is_active?: boolean }) =>
    request<StockLocation>(`/stock-locations/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteLocation: (id: number) => request<void>(`/stock-locations/${id}`, { method: 'DELETE' }),
  categories: () => request<Category[]>('/categories'),
  createCategory: (name: string) => request<Category>('/categories', { method: 'POST', body: JSON.stringify({ name }) }),
  renameCategory: (id: number, name: string) =>
    request<Category>(`/categories/${id}`, { method: 'PATCH', body: JSON.stringify({ name }) }),
  deleteCategory: (id: number) => request<void>(`/categories/${id}`, { method: 'DELETE' }),
  units: () => request<Unit[]>('/units'),
  createUnit: (name: string) => request<Unit>('/units', { method: 'POST', body: JSON.stringify({ name }) }),
  renameUnit: (id: number, name: string) => request<Unit>(`/units/${id}`, { method: 'PATCH', body: JSON.stringify({ name }) }),
  deleteUnit: (id: number) => request<void>(`/units/${id}`, { method: 'DELETE' }),
  groups: () => request<AccGroup[]>('/acc-groups'),
  createGroup: (body: Record<string, unknown>) => request<AccGroup>('/acc-groups', { method: 'POST', body: JSON.stringify(body) }),
  updateGroup: (id: number, body: Record<string, unknown>) => request<AccGroup>(`/acc-groups/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteGroup: (id: number) => request<void>(`/acc-groups/${id}`, { method: 'DELETE' }),
  ledgers: (includeInactive = false) => request<AccLedger[]>(`/acc-ledgers${includeInactive ? '?include_inactive=true' : ''}`),
  createLedger: (body: Record<string, unknown>) => request<AccLedger>('/acc-ledgers', { method: 'POST', body: JSON.stringify(body) }),
  updateLedger: (id: number, body: Record<string, unknown>) => request<AccLedger>(`/acc-ledgers/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteLedger: (id: number) => request<void>(`/acc-ledgers/${id}`, { method: 'DELETE' }),
  stock: (locationId?: number) => request<StockRow[]>(`/stock${locationId ? `?location_id=${locationId}` : ''}`),
  openingStock: (body: { product_id: number; quantity: number; batch_no?: string; location_id?: number }) =>
    request<{ stock_qty: number }>('/stock/opening', { method: 'POST', body: JSON.stringify(body) }),
}
