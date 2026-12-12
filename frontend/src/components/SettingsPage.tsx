import { useEffect, useState, type FormEvent } from 'react'
import { Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, type Firm } from '@/lib/api'

const BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export function SettingsPage({ onSaved }: { onSaved: () => void }) {
  const [firm, setFirm] = useState<Firm | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.firm().then(setFirm).catch((e: Error) => setError(e.message))
  }, [])

  async function save(e: FormEvent) {
    e.preventDefault()
    if (!firm) return
    setBusy(true)
    setError('')
    try {
      setFirm(await api.updateFirm(firm))
      toast.success('Business details saved')
      onSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save')
    } finally {
      setBusy(false)
    }
  }

  const field = (key: keyof Firm, label: string, props: { placeholder?: string; maxLength?: number; required?: boolean } = {}) => (
    <label className="block space-y-1 text-sm">
      <span className="text-muted-foreground">{label}</span>
      <Input
        value={firm?.[key] ?? ''}
        onChange={(e) => setFirm((f) => (f ? { ...f, [key]: e.target.value } : f))}
        className="h-10"
        {...props}
      />
    </label>
  )

  return (
    <div className="fade-up grid gap-6 lg:grid-cols-2">
      <form onSubmit={save} className="space-y-4 rounded-2xl border bg-card p-5">
        <div>
          <h2 className="text-lg font-semibold">Business details</h2>
          <p className="text-sm text-muted-foreground">Printed on every invoice you send.</p>
        </div>
        {field('firm_name', 'Business name', { required: true, maxLength: 150 })}
        {field('address', 'Address', { maxLength: 300, placeholder: 'Street, city, PIN' })}
        <div className="grid gap-4 sm:grid-cols-2">
          {field('gstin', 'GSTIN', { maxLength: 20, placeholder: '27ABCDE1234F1Z5' })}
          {field('state_code', 'State code', { maxLength: 2, placeholder: '27' })}
          {field('phone', 'Phone', { maxLength: 20 })}
          {field('email', 'Email', { maxLength: 254 })}
        </div>
        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
        <Button type="submit" disabled={busy || !firm}>
          {busy && <Loader2 className="animate-spin" />} Save
        </Button>
      </form>

      <section className="space-y-3 rounded-2xl border bg-card p-5 text-sm">
        <h2 className="text-lg font-semibold">WhatsApp</h2>
        <p className="text-muted-foreground">Send a text or a voice note to your business WhatsApp number and the assistant creates the bill or answers the question, same as the mic here.</p>
        <ol className="list-decimal space-y-1 pl-5 text-muted-foreground">
          <li>Create a Meta developer app and add WhatsApp.</li>
          <li>Put the access token, phone number id and verify token in <code>backend/.env</code>.</li>
          <li>In Meta, set the webhook URL below and subscribe to <code>messages</code>.</li>
        </ol>
        <p className="break-all rounded-lg bg-secondary px-3 py-2 font-mono text-xs">{BASE || window.location.origin}/api/v1/whatsapp/webhook</p>
        <p className="text-xs text-muted-foreground">Try: “Rahul ke liye sales bill banao”, “Who owes me the most?”, “new purchase”.</p>
      </section>
    </div>
  )
}
