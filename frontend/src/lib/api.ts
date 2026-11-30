import type { Batch, Invoice, InvoiceSummary, Lang, Outstanding, Party, Product, RateType, TaxType, VoiceReply } from './types'

const BASE = (import.meta.env.VITE_API_URL ?? 'https://backend-sigma-sable-68.vercel.app').replace(/\/$/, '')
const KEY = import.meta.env.VITE_API_KEY ?? ''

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
    throw new ApiError(res.status, detail)
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T)
}

export const api = {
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
    },
  ) =>
    request<Invoice>(`/invoices/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  say: (id: string, text: string, source: 'voice' | 'typed', language: Lang) =>
    request<VoiceReply>(`/invoices/${id}/voice`, { method: 'POST', body: JSON.stringify({ text, source, language }) }),
  listInvoices: () => request<InvoiceSummary[]>('/invoices?status=SAVED&limit=100'),
  startReturn: (source_invoice_id: string) =>
    request<Invoice>('/invoices/return', { method: 'POST', body: JSON.stringify({ source_invoice_id }) }),
  batches: (productId: number) => request<Batch[]>(`/products/${productId}/batches`),
  outstanding: (partyId: number) => request<Outstanding>(`/parties/${partyId}/outstanding`),
  products: () => request<Product[]>('/products'),
  parties: (type?: 'CUSTOMER' | 'SUPPLIER') => request<Party[]>(`/parties${type ? `?type=${type}` : ''}`),
}
