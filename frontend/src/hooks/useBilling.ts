import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, api } from '@/lib/api'
import type { Invoice, ItemInput, Lang, VoiceReply } from '@/lib/types'

type NewBillType = 'SALES' | 'PURCHASE'

const STORAGE_KEY = 'vb.invoiceId'

/** Owns the current draft invoice and every round-trip to the backend. */
export function useBilling(language: Lang) {
  const [invoice, setInvoice] = useState<Invoice | null>(null)
  const [reply, setReply] = useState<VoiceReply | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [savedBill, setSavedBill] = useState<Invoice | null>(null)
  const invoiceRef = useRef<Invoice | null>(null)
  const billTypeRef = useRef<NewBillType>('SALES')

  const apply = useCallback((inv: Invoice) => {
    invoiceRef.current = inv
    if (inv.bill_type === 'SALES' || inv.bill_type === 'PURCHASE') billTypeRef.current = inv.bill_type
    setInvoice(inv)
  }, [])

  const startNew = useCallback(
    async (billType?: NewBillType) => {
      setBusy(true)
      setError(null)
      try {
        const inv = await api.createInvoice(billType ?? billTypeRef.current, language)
        localStorage.setItem(STORAGE_KEY, inv.id)
        setReply(null)
        setSavedBill(null)
        apply(inv)
      } catch (e) {
        setError(e instanceof ApiError ? e.message : 'Could not start a new bill.')
      } finally {
        setBusy(false)
      }
    },
    [apply, language],
  )

  // Resume the draft from last time, or open a fresh one.
  useEffect(() => {
    let alive = true
    ;(async () => {
      const saved = localStorage.getItem(STORAGE_KEY)
      if (saved) {
        try {
          const inv = await api.getInvoice(saved)
          if (alive && inv.status === 'DRAFT') return apply(inv)
        } catch {
          /* fall through to a new draft */
        }
      }
      if (alive) void startNew('SALES')
    })()
    return () => {
      alive = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const send = useCallback(
    async (text: string, source: 'voice' | 'typed'): Promise<VoiceReply | null> => {
      const current = invoiceRef.current
      if (!current) return null
      setBusy(true)
      setError(null)
      try {
        const r = await api.say(current.id, text, source, language)
        setReply(r)
        apply(r.invoice)
        if (r.status === 'saved') setSavedBill(r.invoice)
        if (r.status === 'deleted') void startNew(r.invoice.bill_type.startsWith('PURCHASE') ? 'PURCHASE' : 'SALES')
        return r
      } catch (e) {
        setError(e instanceof ApiError ? e.message : 'Something went wrong.')
        return null
      } finally {
        setBusy(false)
      }
    },
    [apply, language, startNew],
  )

  /** Form entry of a bill line (same rules as voice). Returns the reply so the UI can show its messages. */
  const manual = useCallback(
    async (call: (id: string, language: Lang) => Promise<VoiceReply>): Promise<VoiceReply | null> => {
      const current = invoiceRef.current
      if (!current) return null
      setBusy(true)
      setError(null)
      try {
        const r = await call(current.id, language)
        setReply(r)
        apply(r.invoice)
        return r
      } catch (e) {
        setError(e instanceof ApiError ? e.message : 'Something went wrong.')
        return null
      } finally {
        setBusy(false)
      }
    },
    [apply, language],
  )
  const addItem = useCallback((body: ItemInput) => manual((id, lang) => api.addItem(id, body, lang)), [manual])
  const editItem = useCallback(
    (itemId: string, body: Partial<Omit<ItemInput, 'product_id'>>) => manual((id, lang) => api.editItem(id, itemId, body, lang)),
    [manual],
  )
  const removeItem = useCallback((itemId: string) => manual((id, lang) => api.removeItem(id, itemId, lang)), [manual])

  const patch = useCallback(
    async (body: Parameters<typeof api.patchInvoice>[1]) => {
      const current = invoiceRef.current
      if (!current) return
      setError(null)
      try {
        apply(await api.patchInvoice(current.id, body))
      } catch (e) {
        setError(e instanceof ApiError ? e.message : 'Could not update the bill.')
      }
    },
    [apply],
  )

  /** Open an invoice created elsewhere (e.g. a return started from Saved bills). */
  const adopt = useCallback(
    (inv: Invoice) => {
      localStorage.setItem(STORAGE_KEY, inv.id)
      setReply(null)
      setSavedBill(null)
      apply(inv)
    },
    [apply],
  )

  return { invoice, reply, busy, error, savedBill, send, addItem, editItem, removeItem, patch, startNew, adopt, clearError: () => setError(null) }
}
