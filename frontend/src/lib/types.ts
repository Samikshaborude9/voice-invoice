export type BillType = 'SALES' | 'PURCHASE' | 'SALES_RETURN' | 'PURCHASE_RETURN'
export type TaxType = 'E' | 'I' | 'N'
export type RateType = 'CASH' | 'CREDIT' | 'OUTLET' | 'MRP'
export type Lang = 'auto' | 'en' | 'hi' | 'mr'

export interface InvoiceItem {
  id: string
  line_no: number
  product_id: number
  product_name: string
  unit: string
  hsn_code: string | null
  quantity: number
  rate: number
  discount_pct: number
  discount_amt: number
  gst_rate: number
  taxable_amt: number
  gst_amt: number
  line_total: number
  batch_id: number | null
  batch_no: string | null
  exp_date: string | null
  mrp: number
  free_qty: number
  scheme_pct: number
  scheme_amt: number
  cgst_amt: number
  sgst_amt: number
  igst_amt: number
  ref_item_id: string | null
  returned_qty: number
}

export interface PendingQuestion {
  kind: 'product' | 'party' | 'quantity' | 'batch' | 'confirm_save' | 'confirm_delete' | 'master_confirm' | 'receipt_party' | 'receipt_confirm' | 'receipt_reverse'
  prompt: string
  options: { index: number; label: string }[]
}

export interface Invoice {
  id: string
  bill_type: BillType
  bill_number: string | null
  status: 'DRAFT' | 'SAVED' | 'CANCELLED'
  party_id: number | null
  party_name: string | null
  supplier_bill_no: string | null
  location_id: number | null
  location_name: string | null
  language: string
  subtotal: number
  discount_total: number
  taxable_total: number
  gst_total: number
  freight: number
  round_off: number
  grand_total: number
  bill_date: string | null
  tax_type: TaxType
  rate_type: RateType
  pay_mode: 'CASH' | 'CREDIT'
  payment_term: string | null
  cash_paid: number
  bank_paid: number
  bank_mode: string | null
  credit_amount: number
  postage: number
  gross_bill_discount: number
  narration: string | null
  cgst_total: number
  sgst_total: number
  igst_total: number
  ref_invoice_id: string | null
  items: InvoiceItem[]
  pending: PendingQuestion | null
  current_line_id: string | null
  highlight_line_id: string | null
  version: number
  created_at: string
  saved_at: string | null
}

export interface ReplyMessage {
  kind: 'success' | 'error' | 'question' | 'warning'
  text: string
}

export interface VoiceReply {
  invoice: Invoice
  messages: ReplyMessage[]
  speak: string
  status: 'ok' | 'clarify' | 'confirm' | 'unclear' | 'error' | 'saved' | 'deleted'
  lang: 'en' | 'hi' | 'mr'
  transcript: string
  normalized: string
  parser: string
  actions: Record<string, unknown>[]
  listen_again: boolean
  master_changed: boolean
  receipt_changed?: boolean
}

export interface Product {
  id: number
  sku: string
  name: string
  category: string
  unit: string
  hsn_code: string | null
  gst_rate: number
  sale_price: number
  purchase_price: number
  stock_qty: number
  reorder_level: number
  aliases: string[]
  is_active: boolean
}

export interface Party {
  id: number
  name: string
  party_type: 'CUSTOMER' | 'SUPPLIER'
  phone: string | null
  gstin: string | null
  city: string | null
  gst_state_code: string | null
  credit_limit: number | null
  address: string | null
  opening_balance: number
  aliases: string[]
  is_active: boolean
}

export interface Batch {
  id: number
  batch_no: string
  exp_date: string
  expired: boolean
  mrp: number
  purchase_rate: number
  sale_rate_cash: number
  sale_rate_credit: number
  sale_rate_outlet: number
  on_hand: number
}

/** Udhaar: money received from a party (RECEIVED) or paid to one (PAID). Never edited, only reversed. */
export interface Receipt {
  id: string
  receipt_number: string
  direction: 'RECEIVED' | 'PAID'
  party_id: number
  party_name: string
  amount: number
  mode: 'CASH' | 'UPI' | 'BANK'
  receipt_date: string
  narration: string | null
  status: 'ACTIVE' | 'REVERSED'
  source: string
  created_at: string | null
  reversed_at: string | null
}

export interface ReceiptInput {
  party_id: number
  direction: Receipt['direction']
  amount: number
  mode: Receipt['mode']
  narration?: string
}

/** Customer: what they owe us. Supplier: what we owe them. Negative = advance. */
export interface PartyBalance {
  party_id: number
  name: string
  party_type: 'CUSTOMER' | 'SUPPLIER'
  phone: string | null
  city: string | null
  outstanding: number
}

export interface Outstanding {
  party_id: number
  name: string
  outstanding: number
  credit_limit: number | null
}

export interface InvoiceSummary {
  id: string
  bill_type: BillType
  bill_number: string | null
  status: string
  party_name: string | null
  grand_total: number
  item_count: number
  created_at: string
  saved_at: string | null
}

export interface StockLocation {
  id: number
  name: string
  default_purchase: boolean
  default_sales: boolean
  is_active: boolean
  stock_qty: number
}

export interface Category {
  id: number
  name: string
  is_active: boolean
  product_count: number
}

export interface Unit {
  id: number
  name: string
  is_active: boolean
  product_count: number
}

export interface StockRow {
  product_id: number
  product_name: string
  unit: string
  location_id: number | null
  location_name: string | null
  batch_id: number
  batch_no: string
  exp_date: string
  on_hand: number
}

export type ProductInput = {
  name: string
  category: string
  unit: string
  hsn_code?: string | null
  gst_rate?: number
  sale_price?: number
  purchase_price?: number
  reorder_level?: number
  opening_qty?: number | null
}

export type PartyInput = {
  name: string
  party_type: 'CUSTOMER' | 'SUPPLIER'
  phone?: string | null
  gstin?: string | null
  city?: string | null
  address?: string | null
  credit_limit?: number | null
  opening_balance?: number | null
}

export type ItemInput = {
  product_id: number
  quantity: number
  rate?: number
  gst?: number
  discount?: number
  free_qty?: number
  scheme?: number
  mrp?: number
  batch_no?: string
  expiry?: string // yyyy-mm-dd
}

export interface AccGroup {
  id: number
  name: string
  under_group_id: number | null
  under_group_name: string | null
  affect_gross_profit: string
  nature: string
  is_fixed: boolean
  ledger_count: number
}

export interface AccLedger {
  id: number
  name: string
  group_id: number
  group_name: string | null
  contact: string | null
  gstin: string | null
  pan: string | null
  address: string | null
  opening_balance: number
  dr_cr_type: 'DR' | 'CR'
  description: string | null
  bank_name: string | null
  account_no: string | null
  ifsc_code: string | null
  upi_id: string | null
  is_default_bank: boolean
  is_active: boolean
  is_fixed: boolean
}
