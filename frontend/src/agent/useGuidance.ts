import { useCallback, useEffect, useRef, useState } from 'react'
import type { Guidance, GuidanceStep } from '@/lib/agentTypes'
import type { RouteId } from '@/lib/routes'
import { defaultCompletion, findTarget, targetSelector, waitForTarget, type Completion, type GuideTarget } from './targets'

/**
 * GuidanceController: runs the AI agent's on-screen walkthroughs.
 *
 * Guided mode: the pointer sits on a step's target; the USER performs the action; the controller notices
 * (click / value / input, see targets.ts) and moves to the next step. Nothing is ever clicked, typed or
 * submitted for the user, and no business data is touched: this is purely a visual layer.
 *
 * Agent Action mode: `point()` briefly shows which control an agent action (navigate, open a bill...) is
 * using. Those actions run through the existing action registry, with its confirmations.
 */
export interface GuidanceSession {
  id: number
  title: string | null
  steps: GuidanceStep[]
  index: number
  paused: boolean
  finished: boolean
}

export interface PointerNote {
  id: number
  target: GuideTarget
  note: string
}

const COMPLETE_DELAY = 280 // let the UI react to the click (a dialog opens, a page loads) before moving on
const TYPE_IDLE = 1500 // typing then pausing this long counts as "entered"
const LOST_AFTER = 1500 // a vanished target for this long: jump to the nearest step that is on screen
const DONE_FOR = 2600

export const completionOf = (s: GuidanceStep): Completion =>
  s.completion ?? (s.waitForUserAction === false ? 'manual' : defaultCompletion(s.target))

export function useGuidance(opts: { route: RouteId; onStep?: (step: GuidanceStep, index: number, total: number) => void }) {
  const [session, setSession] = useState<GuidanceSession | null>(null)
  const [point, setPoint] = useState<PointerNote | null>(null)
  const seq = useRef(0)
  const onStep = useRef(opts.onStep)
  useEffect(() => {
    onStep.current = opts.onStep
  })

  const step = session && !session.finished ? session.steps[session.index] : null
  const active = !!step && !session!.paused

  // ------------------------------------------------------------ controls
  const start = useCallback((g: Guidance) => {
    if (!g.enabled || g.steps.length === 0) return
    setPoint(null)
    setSession({ id: ++seq.current, title: g.title ?? null, steps: g.steps, index: 0, paused: false, finished: false })
  }, [])

  const stop = useCallback(() => {
    setSession(null)
    setPoint(null)
  }, [])

  const goTo = useCallback((index: number) => {
    setSession((s) => (s && !s.finished ? { ...s, index: Math.max(0, Math.min(index, s.steps.length - 1)), paused: false } : s))
  }, [])

  /** Moves past step `from` (ignored if the session already moved on, so late events can't skip two steps). */
  const advanceFrom = useCallback((sessionId: number, from: number) => {
    setSession((s) => {
      if (!s || s.id !== sessionId || s.index !== from || s.finished) return s
      return from >= s.steps.length - 1 ? { ...s, finished: true } : { ...s, index: from + 1 }
    })
  }, [])

  const next = useCallback(() => session && advanceFrom(session.id, session.index), [advanceFrom, session])
  const prev = useCallback(() => session && goTo(session.index - 1), [goTo, session])
  const pause = useCallback(() => setSession((s) => (s ? { ...s, paused: true } : s)), [])
  const resume = useCallback(() => setSession((s) => (s ? { ...s, paused: false } : s)), [])

  /** Agent Action mode: show the pointer on `target` for a moment. Resolves false if it isn't on screen. */
  const showPoint = useCallback(async (target: GuideTarget, note: string, o: { holdMs?: number; waitMs?: number } = {}) => {
    const el = await waitForTarget(target, o.waitMs ?? 2500)
    if (!el) return false
    const id = ++seq.current
    setPoint({ id, target, note })
    window.setTimeout(() => setPoint((p) => (p?.id === id ? null : p)), o.holdMs ?? 4500)
    return true
  }, [])
  const clearPoint = useCallback(() => setPoint(null), [])

  // ------------------------------------------------------------ announce each step (voice)
  const sessionId = session?.id
  const index = session?.index
  useEffect(() => {
    if (!session || session.finished || index === undefined) return
    onStep.current?.(session.steps[index], index, session.steps.length)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per step, not on pause / resume
  }, [sessionId, index])

  // A finished walkthrough shows "All done" briefly, then the pointer goes away.
  useEffect(() => {
    if (!session?.finished) return
    const id = session.id
    const t = window.setTimeout(() => setSession((s) => (s?.id === id ? null : s)), DONE_FOR)
    return () => window.clearTimeout(t)
  }, [session])

  // ------------------------------------------------------------ detect that the user did the step
  useEffect(() => {
    if (!active || !step || !session) return
    const kind = completionOf(step)
    if (kind === 'manual') return
    const sel = targetSelector(step.target)
    const from = session.index
    const sid = session.id
    const inTarget = (n: EventTarget | null) => n instanceof Element && !!n.closest(sel)
    let typing = 0
    let doneTimer = 0
    let finished = false
    const complete = (delay = COMPLETE_DELAY) => {
      if (finished) return
      finished = true
      doneTimer = window.setTimeout(() => advanceFrom(sid, from), delay)
    }

    const onClick = (e: MouseEvent) => {
      if (kind === 'click' && inTarget(e.target)) complete()
    }
    const valueOf = (n: EventTarget | null) => (n instanceof HTMLInputElement || n instanceof HTMLTextAreaElement || n instanceof HTMLSelectElement ? n.value.trim() : '')
    const onInput = (e: Event) => {
      if (kind !== 'input' || !inTarget(e.target)) return
      window.clearTimeout(typing)
      if (valueOf(e.target)) typing = window.setTimeout(() => complete(0), TYPE_IDLE)
    }
    const onChange = (e: Event) => {
      if (!inTarget(e.target) || !valueOf(e.target)) return
      // Pickers that publish data-agent-value are judged by that value instead (see below).
      if (kind === 'input' || (kind === 'value' && !(e.target as Element).closest(sel)!.hasAttribute('data-agent-value'))) complete(150)
    }

    // value: the first value seen on each element is its baseline; a new non-empty value means "chosen".
    const baseline = new WeakMap<Element, string>()
    const checkValues = () => {
      for (const el of document.querySelectorAll(sel)) {
        if (!el.hasAttribute('data-agent-value')) continue
        const v = el.getAttribute('data-agent-value') ?? ''
        if (!baseline.has(el)) baseline.set(el, v)
        else if (v && v !== baseline.get(el)) return complete()
      }
    }
    let mo: MutationObserver | null = null
    if (kind === 'value') {
      checkValues()
      mo = new MutationObserver(checkValues)
      mo.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['data-agent-value'] })
    }

    document.addEventListener('click', onClick, true)
    document.addEventListener('input', onInput, true)
    document.addEventListener('change', onChange, true)
    return () => {
      window.clearTimeout(typing)
      window.clearTimeout(doneTimer)
      mo?.disconnect()
      document.removeEventListener('click', onClick, true)
      document.removeEventListener('input', onInput, true)
      document.removeEventListener('change', onChange, true)
    }
  }, [active, advanceFrom, session, step])

  // ------------------------------------------------------------ recover when the target goes away
  // E.g. the user cancels the Add item dialog while on "pick a product": step back to "Add item".
  // Or clicks "Add to bill" before the quantity step noticed: step forward to "Save".
  const route = opts.route
  useEffect(() => {
    if (!active || !step || !session) return
    if (step.route && step.route !== route) return // the pointer offers "Go to …" instead
    let missingSince = 0
    const timer = window.setInterval(() => {
      if (findTarget(step.target)) {
        missingSince = 0
        return
      }
      missingSince ||= performance.now()
      if (performance.now() - missingSince < LOST_AFTER) return
      let best = -1
      for (let d = 1; d < session.steps.length && best < 0; d++) {
        for (const i of [session.index - d, session.index + d]) {
          const s = session.steps[i]
          if (s && (!s.route || s.route === route) && findTarget(s.target)) {
            best = i
            break
          }
        }
      }
      if (best >= 0) goTo(best)
    }, 400)
    return () => window.clearInterval(timer)
  }, [active, goTo, route, session, step])

  return { session, step, point, start, stop, next, prev, skip: next, goTo, pause, resume, showPoint, clearPoint }
}

export type GuidanceController = ReturnType<typeof useGuidance>
