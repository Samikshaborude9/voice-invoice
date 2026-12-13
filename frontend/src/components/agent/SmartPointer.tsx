import { useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { CheckCircle2, ChevronLeft, ChevronRight, MousePointer2, Pause, Play, Sparkles, X } from 'lucide-react'
import { completionOf, type GuidanceController } from '@/agent/useGuidance'
import { targetLabel } from '@/agent/targets'
import { useTargetRect, type Box } from '@/agent/useTargetRect'
import { titleOf, type RouteId } from '@/lib/routes'
import { cn } from '@/lib/utils'

const M = 12 // keep clear of the viewport edges
const GAP = 14 // between target and tooltip
const PAD = 6 // spotlight padding around the target

const HINT = { click: 'Click it to continue', value: 'Choose one to continue', input: 'Type to continue', manual: '' } as const

interface Props {
  g: GuidanceController
  route: RouteId
  onNavigate: (r: RouteId) => void
}

/**
 * The agent's visual pointer: an animated cursor, a spotlight and pulse around the target, and a tooltip
 * with the current instruction and step controls. Purely visual: everything except the tooltip ignores the
 * mouse, so the real controls underneath stay usable. Rendered in a portal above dialogs.
 */
export function SmartPointer({ g, route, onNavigate }: Props) {
  const { session, step, point } = g
  const paused = !!session?.paused
  const finished = !!session?.finished
  const target = point?.target ?? (step && !paused ? step.target : null)
  const box = useTargetRect(target, point ? `p${point.id}` : `${session?.id}:${session?.index}`)

  const tipRef = useRef<HTMLDivElement>(null)
  const [tipH, setTipH] = useState(150)
  useLayoutEffect(() => {
    const el = tipRef.current
    if (!el) return
    const ro = new ResizeObserver(() => setTipH(el.offsetHeight))
    ro.observe(el)
    return () => ro.disconnect()
  })
  // The cursor glides from its last spot to the next target instead of jumping, so remember where it was.
  const here = box ? { x: box.left + Math.min(box.width * 0.6, box.width - 6), y: box.top + Math.min(box.height * 0.62, box.height - 4) } : null
  const [last, setLast] = useState<{ x: number; y: number } | null>(null)
  if (here && (here.x !== last?.x || here.y !== last?.y)) setLast(here)

  if (!session && !point) return null

  const vw = window.innerWidth
  const vh = window.innerHeight
  const w = Math.min(320, vw - 2 * M)
  const place = placeTooltip(box, w, tipH, vw, vh)
  const cursor = here ?? last
  const guided = !point && !!step && !paused
  const total = session?.steps.length ?? 0
  const kind = step ? completionOf(step) : 'manual'
  const wrongPage = !!step?.route && step.route !== route

  return createPortal(
    <div data-guidance-ui className="pointer-events-none fixed inset-0 z-[70]" aria-live="polite">
      {/* spotlight + pulse */}
      {box && !finished && (
        <div
          className="guide-move absolute rounded-xl"
          style={{
            top: box.top - PAD,
            left: box.left - PAD,
            width: box.width + 2 * PAD,
            height: box.height + 2 * PAD,
            boxShadow: guided ? '0 0 0 200vmax rgb(2 6 23 / 0.3), 0 0 0 2px var(--primary)' : '0 0 0 2px var(--primary)',
          }}
        >
          <span className="guide-pulse absolute inset-0 rounded-xl border-2 border-primary" />
        </div>
      )}

      {/* animated cursor */}
      {cursor && !finished && (
        <div className="guide-move absolute left-0 top-0" style={{ transform: `translate(${cursor.x - 5}px, ${cursor.y - 5}px)`, opacity: box ? 1 : 0 }}>
          <span className="guide-tap absolute -left-2 -top-2 h-5 w-5 rounded-full bg-primary/50" />
          <MousePointer2 className="guide-nudge relative h-7 w-7 fill-primary text-white drop-shadow-[0_2px_4px_rgb(0_0_0/0.35)]" strokeWidth={1.5} />
        </div>
      )}

      {/* tooltip */}
      {paused ? (
        <div className="pointer-events-auto absolute bottom-5 left-1/2 flex -translate-x-1/2 items-center gap-2 rounded-full border bg-popover px-3 py-1.5 text-sm text-popover-foreground shadow-lg">
          <Sparkles className="h-4 w-4 text-primary" />
          <span>Guidance paused</span>
          <button type="button" onClick={g.resume} className="flex items-center gap-1 rounded-full px-2 py-1 font-medium text-primary hover:bg-accent">
            <Play className="h-3.5 w-3.5" /> Resume
          </button>
          <button type="button" onClick={g.stop} aria-label="Stop guidance" className="rounded-full p-1 text-muted-foreground hover:bg-accent hover:text-foreground">
            <X className="h-4 w-4" />
          </button>
        </div>
      ) : (
        <div
          ref={tipRef}
          role="dialog"
          aria-label={point ? 'AI Agent' : (session?.title ?? 'Guided walkthrough')}
          className="guide-move pointer-events-auto absolute rounded-xl border bg-popover p-3 text-sm text-popover-foreground shadow-xl ring-1 ring-primary/20"
          style={{ top: place.top, left: place.left, width: w }}
        >
          {place.caret !== null && box && (
            <span
              aria-hidden
              className={cn('absolute h-3 w-3 rotate-45 border bg-popover', place.side === 'below' ? '-top-1.5 border-b-0 border-r-0' : '-bottom-1.5 border-l-0 border-t-0')}
              style={{ left: place.caret - 6 }}
            />
          )}
          <div className="mb-1.5 flex items-center gap-2">
            <Sparkles className="h-4 w-4 shrink-0 text-primary" />
            <p className="min-w-0 flex-1 truncate text-xs font-medium text-muted-foreground">
              {point ? 'AI Agent' : finished ? (session?.title ?? 'Walkthrough') : `Step ${session!.index + 1} of ${total}${session?.title ? ` · ${session.title}` : ''}`}
            </p>
            {!point && !finished && (
              <button type="button" onClick={g.pause} aria-label="Pause guidance" title="Pause" className="rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground">
                <Pause className="h-3.5 w-3.5" />
              </button>
            )}
            <button
              type="button"
              onClick={point ? g.clearPoint : g.stop}
              aria-label={point ? 'Hide pointer' : 'Stop guidance'}
              title={point ? 'Hide' : 'Stop guidance'}
              className="rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>

          {finished ? (
            <p className="flex items-center gap-2 font-medium">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" /> You're all set.
            </p>
          ) : (
            <>
              <p className="font-medium leading-snug">{point ? point.note : step!.instruction}</p>
              {!point && !box && (
                <p className="mt-1.5 text-xs text-muted-foreground">
                  {wrongPage ? `This step is on ${titleOf(step!.route!)}.` : `Looking for ${targetLabel(step!.target)} on this screen…`}
                </p>
              )}
              {!point && box && HINT[kind] && <p className="mt-1 text-xs text-muted-foreground">{HINT[kind]}</p>}
            </>
          )}

          {!point && !finished && session && (
            <>
              <div className="mt-2.5 h-1 overflow-hidden rounded-full bg-muted" aria-hidden>
                <div className="guide-move h-full rounded-full bg-primary" style={{ width: `${((session.index + 1) / total) * 100}%` }} />
              </div>
              <div className="mt-2.5 flex items-center gap-2">
                <button
                  type="button"
                  onClick={g.prev}
                  disabled={session.index === 0}
                  className="flex h-8 items-center gap-1 rounded-md px-2 text-xs font-medium hover:bg-accent disabled:pointer-events-none disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" /> Back
                </button>
                {wrongPage && !box && (
                  <button type="button" onClick={() => onNavigate(step!.route!)} className="h-8 rounded-md border px-2.5 text-xs font-medium hover:bg-accent">
                    Go to {titleOf(step!.route!)}
                  </button>
                )}
                <button
                  type="button"
                  onClick={g.next}
                  className={cn(
                    'ml-auto flex h-8 items-center gap-1 rounded-md px-2.5 text-xs font-medium',
                    kind === 'manual' ? 'bg-primary text-primary-foreground hover:bg-primary/90' : 'text-muted-foreground hover:bg-accent hover:text-foreground',
                  )}
                >
                  {kind === 'manual' ? (session.index === total - 1 ? 'Finish' : 'Next') : 'Skip'} <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>,
    document.body,
  )
}

/** Below the target if it fits, else above, else beside it, else docked at the bottom of the screen. */
function placeTooltip(box: Box | null, w: number, h: number, vw: number, vh: number) {
  const clampX = (x: number) => Math.max(M, Math.min(x, vw - w - M))
  if (!box) return { top: vh - h - 24, left: clampX((vw - w) / 2), side: 'dock' as const, caret: null }
  const centre = box.left + box.width / 2
  const left = clampX(box.width >= w ? box.left : centre - w / 2)
  const caret = Math.max(14, Math.min(centre - left, w - 14))
  const below = box.top + box.height + PAD + GAP
  if (below + h <= vh - M) return { top: below, left, side: 'below' as const, caret }
  const above = box.top - PAD - GAP - h
  if (above >= M) return { top: above, left, side: 'above' as const, caret }
  // Tall target: sit beside it, vertically centred on the visible part.
  const top = Math.max(M, Math.min(Math.max(box.top, M) + 24, vh - h - M))
  if (box.left + box.width + GAP + w <= vw - M) return { top, left: box.left + box.width + GAP, side: 'side' as const, caret: null }
  if (box.left - GAP - w >= M) return { top, left: box.left - GAP - w, side: 'side' as const, caret: null }
  return { top: vh - h - M, left: clampX((vw - w) / 2), side: 'dock' as const, caret: null }
}
