import { useEffect, useState } from 'react'
import { findTarget, prefersReducedMotion, type GuideTarget } from './targets'

export interface Box {
  top: number
  left: number
  width: number
  height: number
}

const same = (a: Box | null, b: Box | null) =>
  a === b || (!!a && !!b && Math.abs(a.top - b.top) < 0.5 && Math.abs(a.left - b.left) < 0.5 && Math.abs(a.width - b.width) < 0.5 && Math.abs(a.height - b.height) < 0.5)

// Room the sticky top bar takes; a target hidden under it counts as off screen.
const TOP_BAR = 72

/**
 * Live viewport rectangle of a `data-agent-target` element, or null while it isn't on the page.
 * Waits for the element to render (route changes, dialogs, conditional UI), scrolls it into view once,
 * and re-measures on scroll (any scroll container), resize, layout changes and CSS animations.
 * `key` restarts the lookup (e.g. a new step on the same target).
 */
export function useTargetRect(target: GuideTarget | null, key: string | number = 0): Box | null {
  const [box, setBox] = useState<Box | null>(null)

  useEffect(() => {
    if (!target) return
    let el: HTMLElement | null = null
    let scrolled = false
    let raf = 0

    const ro = new ResizeObserver(() => schedule())
    const measure = () => {
      raf = 0
      if (!el || !el.isConnected || el !== findTarget(target)) {
        const next = findTarget(target)
        if (next !== el) {
          ro.disconnect()
          el = next
          scrolled = false
          if (el) ro.observe(el)
        }
      }
      if (!el) {
        setBox((prev) => (prev === null ? prev : null))
        return
      }
      const r = el.getBoundingClientRect()
      if (!scrolled) {
        scrolled = true
        if (r.top < TOP_BAR || r.bottom > window.innerHeight - 16 || r.left < 0 || r.right > window.innerWidth) {
          el.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'center', inline: 'nearest' })
        }
      }
      const next = { top: r.top, left: r.left, width: r.width, height: r.height }
      setBox((prev) => (same(prev, next) ? prev : next))
    }
    function schedule() {
      if (!raf) raf = requestAnimationFrame(measure)
    }

    // DOM changes outside the pointer's own layer: the target may have appeared, moved or gone.
    const mo = new MutationObserver((records) => {
      if (records.some((m) => !(m.target instanceof Element && m.target.closest('[data-guidance-ui]')))) schedule()
    })
    mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'style', 'hidden', 'aria-hidden', 'data-state', 'data-agent-target'] })
    ro.observe(document.documentElement)
    window.addEventListener('scroll', schedule, true) // capture: catches scrolling inside any container
    window.addEventListener('resize', schedule)
    document.addEventListener('transitionend', schedule, true)
    document.addEventListener('animationend', schedule, true)
    // Dialog zoom-ins and smooth scrolls move things without firing the events above.
    const ticks = [120, 300, 600, 1000].map((ms) => window.setTimeout(schedule, ms))
    schedule()

    return () => {
      cancelAnimationFrame(raf)
      ticks.forEach(window.clearTimeout)
      mo.disconnect()
      ro.disconnect()
      window.removeEventListener('scroll', schedule, true)
      window.removeEventListener('resize', schedule)
      document.removeEventListener('transitionend', schedule, true)
      document.removeEventListener('animationend', schedule, true)
    }
  }, [target, key])

  return target ? box : null
}
