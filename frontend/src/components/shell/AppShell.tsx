import { useEffect, useState, type ReactNode } from 'react'
import { AudioLines, ChevronLeft, ChevronRight, ChevronsUpDown, LogOut, Menu, Moon, Search, Sun, WifiOff } from 'lucide-react'
import { useTheme } from 'next-themes'
import { Dialog as DialogPrimitive } from 'radix-ui'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { NAV, titleOf, type RouteId } from '@/lib/routes'
import { useAuth } from '@/lib/auth'
import { useOnline } from '@/hooks/useOnline'

interface Props {
  route: RouteId
  onNavigate: (r: RouteId) => void
  firmName: string
  onAsk: (text: string) => void
  top?: ReactNode
  children: ReactNode
}

export function AppShell({ route, onNavigate, firmName, onAsk, top, children }: Props) {
  const { user, logout } = useAuth()
  const { resolvedTheme, setTheme } = useTheme()
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('vb.sidebar') === 'collapsed')
  const [drawer, setDrawer] = useState(false)
  const [palette, setPalette] = useState(false)
  const online = useOnline()

  useEffect(() => {
    localStorage.setItem('vb.sidebar', collapsed ? 'collapsed' : 'open')
  }, [collapsed])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPalette(true)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const go = (r: RouteId) => {
    onNavigate(r)
    setDrawer(false)
  }
  const initials = (user?.name || user?.email || '?').slice(0, 2).toUpperCase()
  const firmInitials = (firmName || 'VB').split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase()

  const renderSidebar = (collapsed: boolean) => (
    <nav aria-label="Main" className="flex h-full flex-col gap-1 bg-sidebar px-3 py-4 text-sidebar-foreground">
      <div className="mb-2 flex items-center gap-2 rounded-xl border bg-card px-2.5 py-2">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-secondary text-sm font-semibold">{firmInitials}</span>
        {!collapsed && (
          <div className="min-w-0 flex-1 leading-tight">
            <p className="text-xs text-muted-foreground">Owner</p>
            <p className="truncate text-sm font-medium">{firmName || 'My business'}</p>
          </div>
        )}
        {!collapsed && <ChevronsUpDown className="h-4 w-4 text-muted-foreground" />}
      </div>

      <div className="flex-1 overflow-y-auto pr-1">
        {NAV.map((group) => (
          <div key={group.heading} className="mb-3">
            {!collapsed && <p className="px-2.5 pb-1 pt-2 text-xs text-muted-foreground">{group.heading}</p>}
            {group.items.map((item) => {
              const soon = item.id.startsWith('soon:')
              const active = item.id === route
              const Icon = item.icon
              return (
                <button
                  key={item.id}
                  type="button"
                  disabled={soon}
                  onClick={() => !soon && go(item.id as RouteId)}
                  title={soon ? `${item.label} (coming soon)` : item.label}
                  aria-current={active ? 'page' : undefined}
                  data-agent-target={soon ? undefined : `nav-${item.id}`}
                  className={`flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-left text-sm transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                    active ? 'border bg-sidebar-accent font-medium text-sidebar-accent-foreground' : 'border border-transparent hover:bg-sidebar-accent/60'
                  } ${soon ? 'cursor-not-allowed opacity-45 hover:bg-transparent' : ''} ${collapsed ? 'justify-center' : ''}`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                  {!collapsed && soon && <span className="rounded-full border px-1.5 text-[10px] text-muted-foreground">Soon</span>}
                </button>
              )
            })}
          </div>
        ))}
      </div>

      <div className="mt-1 flex items-center gap-2 rounded-xl border bg-card px-2.5 py-2">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-secondary text-sm font-semibold">{initials}</span>
        {!collapsed && (
          <div className="min-w-0 flex-1 leading-tight">
            <p className="truncate text-sm font-medium">{user?.name || user?.email}</p>
            <p className="truncate text-xs text-muted-foreground">{user?.name ? user.email : 'Owner'}</p>
          </div>
        )}
        <button type="button" onClick={logout} aria-label="Sign out" title="Sign out" className="rounded-md p-2.5 text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </nav>
  )

  return (
    <div className="flex h-svh overflow-hidden bg-background">
      <aside className={`relative hidden shrink-0 border-r transition-[width] duration-200 md:block ${collapsed ? 'w-[76px]' : 'w-64'}`}>
        {renderSidebar(collapsed)}
        <button
          type="button"
          onClick={() => setCollapsed(!collapsed)}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="absolute -right-3.5 top-[24px] z-30 flex h-7 w-7 items-center before:absolute before:-inset-2 before:content-[''] justify-center rounded-full border bg-card text-muted-foreground shadow-sm transition hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {collapsed ? <ChevronRight className="h-3.5 w-3.5" /> : <ChevronLeft className="h-3.5 w-3.5" />}
        </button>
      </aside>
      {/* Mobile menu: Radix handles Escape, focus trapping and returning focus to the menu button. */}
      <DialogPrimitive.Root open={drawer} onOpenChange={setDrawer}>
        <DialogPrimitive.Portal>
          <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-black/60 data-open:animate-in data-open:fade-in-0 md:hidden" />
          <DialogPrimitive.Content
            aria-describedby={undefined}
            className="fixed inset-y-0 left-0 z-50 w-72 max-w-[85vw] border-r outline-none data-open:animate-in data-open:slide-in-from-left md:hidden"
          >
            <DialogPrimitive.Title className="sr-only">Menu</DialogPrimitive.Title>
            {renderSidebar(false)}
          </DialogPrimitive.Content>
        </DialogPrimitive.Portal>
      </DialogPrimitive.Root>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="glass z-20 flex h-16 shrink-0 items-center gap-3 border-b px-4 sm:px-6 lg:px-8">
          <button type="button" className="-ml-2 flex h-10 w-10 items-center justify-center rounded-md text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring md:hidden" onClick={() => setDrawer(true)} aria-label="Open menu">
            <Menu className="h-5 w-5" />
          </button>
          <h1 className="flex items-center gap-2 text-lg font-semibold tracking-tight">
            <AudioLines className="h-4 w-4 text-primary sm:hidden" />
            {titleOf(route)}
          </h1>
          <button
            type="button"
            onClick={() => setPalette(true)}
            className="ml-4 hidden h-10 w-full max-w-md items-center gap-2 rounded-xl border bg-card px-3 text-left text-sm text-muted-foreground hover:text-foreground sm:flex"
          >
            <Search className="h-4 w-4" /> <span className="flex-1">Search or ask…</span>
            <kbd className="rounded border px-1.5 text-xs">Ctrl K</kbd>
          </button>
          <div className="ml-auto flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPalette(true)}
              aria-label="Search or ask"
              className="flex h-10 w-10 items-center justify-center rounded-lg border bg-background text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:hidden"
            >
              <Search className="h-4 w-4" />
            </button>
            {top}
            <button
              type="button"
              onClick={() => setTheme(resolvedTheme === 'dark' ? 'light' : 'dark')}
              aria-label="Toggle dark mode"
              className="flex h-10 w-10 items-center justify-center rounded-lg border bg-background text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {resolvedTheme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>
        {!online && (
          <div role="status" className="flex items-center justify-center gap-2 border-b border-amber-300 bg-amber-50 px-4 py-2 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100">
            <WifiOff className="h-4 w-4 shrink-0" />
            You're offline. Changes and voice commands will fail until you reconnect.
          </div>
        )}
        <main className="flex-1 overflow-y-auto">
          <div className="w-full max-w-[1500px] px-4 py-6 pb-28 sm:px-6 lg:px-8 lg:py-8">{children}</div>
        </main>
      </div>

      <CommandPalette open={palette} onOpenChange={setPalette} onGo={go} onAsk={onAsk} />
    </div>
  )
}

function CommandPalette({ open, onOpenChange, onGo, onAsk }: { open: boolean; onOpenChange: (o: boolean) => void; onGo: (r: RouteId) => void; onAsk: (t: string) => void }) {
  const [q, setQ] = useState('')
  const [picked, setPicked] = useState<number | null>(null)
  const items = NAV.flatMap((g) => g.items).filter((i) => !i.id.startsWith('soon:'))
  const query = q.trim()
  const hits = items.filter((i) => !query || i.label.toLowerCase().includes(query.toLowerCase()))
  // Options: every matching page, then "Ask the assistant" when something is typed.
  const count = hits.length + (query ? 1 : 0)
  // A sentence ("who owes us…") defaults to asking; a single word defaults to the first page.
  const fallback = query && query.includes(' ') && hits.length !== 1 ? hits.length : 0
  const active = picked === null ? fallback : Math.min(picked, Math.max(count - 1, 0))
  const close = () => {
    onOpenChange(false)
    setQ('')
    setPicked(null)
  }
  const choose = (i: number) => {
    if (i < hits.length) onGo(hits[i].id as RouteId)
    else if (query) onAsk(query)
    else return
    close()
  }
  const optionClass = (i: number) =>
    `flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm ${i === active ? 'bg-accent text-accent-foreground' : 'hover:bg-accent/60'}`
  return (
    <Dialog open={open} onOpenChange={(o) => (o ? onOpenChange(true) : close())}>
      <DialogContent className="top-[20%] translate-y-0 gap-3 p-4 sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="sr-only">Search or ask</DialogTitle>
        </DialogHeader>
        <Input
          autoFocus
          value={q}
          onChange={(e) => {
            setQ(e.target.value)
            setPicked(null)
          }}
          placeholder="Go to a page, or ask “who owes us the most?”"
          aria-label="Search pages or ask the assistant"
          role="combobox"
          aria-expanded={count > 0}
          aria-controls="palette-list"
          aria-activedescendant={count > 0 ? `palette-opt-${active}` : undefined}
          className="h-11"
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
              e.preventDefault()
              if (count === 0) return
              setPicked((active + (e.key === 'ArrowDown' ? 1 : count - 1)) % count)
            } else if (e.key === 'Enter') {
              e.preventDefault()
              choose(active)
            }
          }}
        />
        <ul id="palette-list" role="listbox" aria-label="Results" className="max-h-72 overflow-y-auto">
          {hits.map((it, i) => (
            <li key={it.id} id={`palette-opt-${i}`} role="option" aria-selected={i === active}>
              <button type="button" tabIndex={-1} onMouseEnter={() => setPicked(i)} onClick={() => choose(i)} className={optionClass(i)}>
                <it.icon className="h-4 w-4 text-muted-foreground" /> {it.label}
                <span className="ml-auto text-xs text-muted-foreground">{it.hint}</span>
              </button>
            </li>
          ))}
          {query && (
            <li id={`palette-opt-${hits.length}`} role="option" aria-selected={active === hits.length}>
              <button type="button" tabIndex={-1} onMouseEnter={() => setPicked(hits.length)} onClick={() => choose(hits.length)} className={`${optionClass(hits.length)} text-primary`}>
                <AudioLines className="h-4 w-4" /> Ask the assistant: “{query}”
              </button>
            </li>
          )}
        </ul>
        <p className="hidden text-xs text-muted-foreground sm:block">↑ ↓ to move · Enter to open · Esc to close</p>
      </DialogContent>
    </Dialog>
  )
}
