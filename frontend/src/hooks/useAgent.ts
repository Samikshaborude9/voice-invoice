import { useCallback, useEffect, useRef, useState } from 'react'
import { actionStatus, runAction, type AgentContext } from '@/agent/registry'
import { ApiError, api } from '@/lib/api'
import { AgentResponseSchema, type AgentRequest } from '@/lib/agentTypes'
import type { RouteId } from '@/lib/routes'
import type { Invoice, Lang } from '@/lib/types'

export type AgentMessage =
  | { id: number; role: 'user'; text: string; source: 'voice' | 'typed' }
  | { id: number; role: 'agent'; text: string; suggestions?: string[] }
  | { id: number; role: 'status'; text: string; ok: boolean }
  | { id: number; role: 'error'; text: string }

type NewMessage = AgentMessage extends unknown ? (AgentMessage extends infer M ? (M extends AgentMessage ? Omit<M, 'id'> : never) : never) : never

export type AgentStatus = 'idle' | 'thinking' | 'acting' | 'confirming'

interface Pending {
  prompt: string
  run: () => Promise<{ ok: boolean; note: string }>
}

const STORAGE = 'vb.agent.chat'
const load = (): AgentMessage[] => {
  try {
    const raw = sessionStorage.getItem(STORAGE)
    return raw ? (JSON.parse(raw) as AgentMessage[]) : []
  } catch {
    return []
  }
}

/**
 * The AI agent conversation. Lives in App so it survives navigation: the agent can take the user to
 * another page and keep guiding them from the dock there.
 */
export function useAgent(opts: { language: Lang; route: RouteId; invoice: Invoice | null; ctx: AgentContext }) {
  const [messages, setMessages] = useState<AgentMessage[]>(load)
  const [status, setStatus] = useState<AgentStatus>('idle')
  const [activity, setActivity] = useState('')
  const [pending, setPending] = useState<Pending | null>(null)
  /** True while a conversation is going on outside the Agent page (shows the dock). */
  const [docked, setDocked] = useState(false)
  const nextId = useRef(messages.reduce((m, x) => Math.max(m, x.id), 0))
  const optsRef = useRef(opts)
  useEffect(() => {
    optsRef.current = opts
  })
  useEffect(() => {
    sessionStorage.setItem(STORAGE, JSON.stringify(messages.slice(-60)))
  }, [messages])

  const push = useCallback((m: NewMessage) => {
    setMessages((all) => [...all.slice(-59), { ...m, id: ++nextId.current } as AgentMessage])
  }, [])

  /** Sends one user turn. Resolves to the agent's reply text (for speaking), or null on failure. */
  const send = useCallback(
    async (text: string, source: 'voice' | 'typed' = 'typed'): Promise<string | null> => {
      const message = text.trim()
      if (!message) return null
      const { language, route, invoice, ctx } = optsRef.current
      setPending(null) // a new request replaces an unanswered question
      push({ role: 'user', text: message, source })
      setStatus('thinking')
      setActivity('Understanding your request…')
      const history: AgentRequest['history'] = messages
        .filter((m): m is Extract<AgentMessage, { role: 'user' | 'agent' }> => m.role === 'user' || m.role === 'agent')
        .slice(-8)
        .map((m) => ({ role: m.role, text: m.text.slice(0, 1500) }))
      try {
        const raw = await api.agentChat({
          message: message.slice(0, 500),
          language,
          history,
          context: {
            route,
            invoice_id: invoice?.id,
            bill_type: invoice?.bill_type,
            item_count: invoice?.items.length,
          },
        })
        const parsed = AgentResponseSchema.safeParse(raw)
        if (!parsed.success) {
          push({ role: 'error', text: 'I got a reply I could not use, so I did nothing. Please try again.' })
          return null
        }
        const reply = parsed.data
        push({ role: 'agent', text: reply.message, suggestions: reply.suggestions })

        setStatus('acting')
        // A reply that does something replaces any walkthrough still on screen.
        if (reply.actions.length > 0 || reply.guidance?.enabled) ctx.stopGuidance()
        let blocked = false
        for (const action of reply.actions) {
          setActivity(actionStatus(action))
          const result = await runAction(action, ctx)
          push({ role: 'status', text: result.note, ok: result.ok })
          if (action.type === 'navigate' || action.type === 'open_create_invoice_form' || action.type === 'open_report' || action.type === 'search_records') {
            setDocked(true)
          }
          if (result.confirm) {
            setPending(result.confirm)
            push({ role: 'agent', text: result.confirm.prompt })
            blocked = true
            break
          }
          if (!result.ok) break
        }
        const guide = reply.guidance
        if (guide?.enabled && guide.steps.length > 0 && !blocked) {
          ctx.startGuidance(guide)
          setDocked(true)
          const n = guide.steps.length
          push({ role: 'status', text: `Guided walkthrough started: ${n} step${n === 1 ? '' : 's'}. Follow the pointer.`, ok: true })
        }
        return reply.message
      } catch (e) {
        const detail = e instanceof ApiError ? (e.status === 0 ? e.message : `The agent is unavailable right now (${e.message}).`) : 'Something went wrong.'
        push({ role: 'error', text: `${detail} You can keep using the app normally.` })
        return null
      } finally {
        setStatus('idle')
        setActivity('')
      }
    },
    [messages, push],
  )

  const confirm = useCallback(async () => {
    const p = pending
    if (!p) return
    setPending(null)
    push({ role: 'user', text: 'Yes, go ahead.', source: 'typed' })
    setStatus('acting')
    setActivity('Performing action…')
    try {
      const r = await p.run()
      push({ role: 'status', text: r.note, ok: r.ok })
    } finally {
      setStatus('idle')
      setActivity('')
    }
  }, [pending, push])

  const cancel = useCallback(() => {
    if (!pending) return
    setPending(null)
    push({ role: 'user', text: 'No, cancel.', source: 'typed' })
    push({ role: 'agent', text: 'Okay, I left everything as it was.' })
  }, [pending, push])

  const note = useCallback((text: string, kind: 'error' | 'agent' = 'error') => push({ role: kind, text }), [push])

  const clear = useCallback(() => {
    setMessages([])
    setPending(null)
    setDocked(false)
    sessionStorage.removeItem(STORAGE)
  }, [])

  return {
    messages,
    status: pending ? ('confirming' as AgentStatus) : status,
    activity,
    pending,
    docked,
    setDocked,
    send,
    confirm,
    cancel,
    clear,
    note,
  }
}
