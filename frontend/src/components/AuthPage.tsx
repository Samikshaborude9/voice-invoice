import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowRight, AudioLines, Eye, EyeOff, Loader2, Lock, Mail, Mic, ShieldCheck, User, Zap } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, type AuthConfig } from '@/lib/api'
import { useAuth } from '@/lib/auth'

interface GoogleId {
  initialize: (o: { client_id: string; callback: (r: { credential: string }) => void }) => void
  renderButton: (el: HTMLElement, o: Record<string, unknown>) => void
}
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } }
  }
}

function loadGoogleScript(): Promise<void> {
  return new Promise((resolve, reject) => {
    if (window.google) return resolve()
    const s = document.createElement('script')
    s.src = 'https://accounts.google.com/gsi/client'
    s.async = true
    s.onload = () => resolve()
    s.onerror = () => reject(new Error('Could not load Google sign-in'))
    document.head.appendChild(s)
  })
}

export function AuthPage() {
  const { accept } = useAuth()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [config, setConfig] = useState<AuthConfig | null>(null)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const googleRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    api.authConfig().then(setConfig).catch(() => setConfig({ google_client_id: null, allow_signup: true }))
  }, [])

  useEffect(() => {
    const clientId = config?.google_client_id
    if (!clientId) return
    loadGoogleScript()
      .then(() => {
        window.google!.accounts.id.initialize({
          client_id: clientId,
          callback: ({ credential }) => {
            setBusy(true)
            setError('')
            api
              .googleLogin(credential)
              .then(accept)
              .catch((e: Error) => setError(e.message))
              .finally(() => setBusy(false))
          },
        })
        if (googleRef.current) {
          window.google!.accounts.id.renderButton(googleRef.current, { theme: 'outline', size: 'large', width: 320, text: 'continue_with' })
        }
      })
      .catch((e: Error) => setError(e.message))
  }, [config, accept])

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      accept(mode === 'login' ? await api.login({ email, password }) : await api.signup({ email, password, name }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setBusy(false)
    }
  }

  const [showPw, setShowPw] = useState(false)
  const signupOpen = config?.allow_signup !== false
  const isLogin = mode === 'login'
  const fieldCls = 'h-11 rounded-xl pl-10 text-sm'
  const features = [
    { icon: Mic, title: 'Speak your invoice', text: 'Say the items and quantities, and the bill builds itself.' },
    { icon: Zap, title: 'Done in seconds', text: 'Skip the typing. Generate GST-ready invoices instantly.' },
    { icon: ShieldCheck, title: 'Safe and organised', text: 'Customers, items and bills kept together in one place.' },
  ]

  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-2">
      {/* Brand panel */}
      <aside className="relative hidden overflow-hidden bg-neutral-950 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute -left-24 -top-24 h-96 w-96 rounded-full bg-primary/30 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -right-20 h-96 w-96 rounded-full bg-primary/20 blur-3xl" />
        <div className="relative flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-lg shadow-primary/30">
            <AudioLines className="h-5 w-5" />
          </span>
          <span className="text-xl font-semibold tracking-tight">CounterTalk</span>
        </div>

        <div className="relative space-y-10">
          <div className="space-y-4">
            <h2 className="text-4xl font-semibold leading-tight tracking-tight">
              Billing at the <span className="text-primary">speed of speech.</span>
            </h2>
            <p className="max-w-md text-base text-white/60">Create professional invoices just by talking. No forms, no fuss.</p>
          </div>
          <ul className="space-y-5">
            {features.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex items-start gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 text-primary ring-1 ring-white/10">
                  <Icon className="h-5 w-5" />
                </span>
                <div>
                  <p className="font-medium">{title}</p>
                  <p className="text-sm text-white/55">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="relative text-xs text-white/40">© {new Date().getFullYear()} CounterTalk</p>
      </aside>

      {/* Form panel */}
      <main className="flex items-center justify-center px-5 py-10 sm:px-8">
        <div className="w-full max-w-md space-y-7">
          <div className="flex items-center gap-2.5 lg:hidden">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <AudioLines className="h-5 w-5" />
            </span>
            <span className="text-lg font-semibold">CounterTalk</span>
          </div>

          <div className="space-y-1.5">
            <h1 className="text-3xl font-semibold tracking-tight">{isLogin ? 'Welcome back' : 'Create your account'}</h1>
            <p className="text-sm text-muted-foreground">
              {isLogin ? 'Sign in to continue to your dashboard.' : 'Start creating invoices with your voice.'}
            </p>
          </div>

          <form onSubmit={submit} className="space-y-4">
            {!isLogin && (
              <div className="space-y-1.5">
                <label htmlFor="name" className="text-sm font-medium">Full name</label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <Input id="name" placeholder="Jane Doe" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" className={fieldCls} />
                </div>
              </div>
            )}
            <div className="space-y-1.5">
              <label htmlFor="email" className="text-sm font-medium">Email</label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input id="email" type="email" required placeholder="you@company.com" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" className={fieldCls} />
              </div>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="password" className="text-sm font-medium">Password</label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="password"
                  type={showPw ? 'text' : 'password'}
                  required
                  minLength={isLogin ? 1 : 8}
                  placeholder={isLogin ? 'Enter your password' : 'At least 8 characters'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete={isLogin ? 'current-password' : 'new-password'}
                  className={fieldCls + ' pr-11'}
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? 'Hide password' : 'Show password'}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md p-1 text-muted-foreground hover:text-foreground"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {error && (
              <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {error}
              </p>
            )}

            <Button type="submit" disabled={busy} className="h-11 w-full rounded-xl text-sm font-semibold shadow-md shadow-primary/20">
              {busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {isLogin ? 'Sign in' : 'Create account'}
              {!busy && <ArrowRight className="ml-2 h-4 w-4" />}
            </Button>
          </form>

          {config?.google_client_id && (
            <>
              <div className="flex items-center gap-3 text-xs uppercase tracking-wider text-muted-foreground">
                <span className="h-px flex-1 bg-border" /> or continue with <span className="h-px flex-1 bg-border" />
              </div>
              <div ref={googleRef} className="flex justify-center" />
            </>
          )}

          {signupOpen && (
            <p className="text-center text-sm text-muted-foreground">
              {isLogin ? "Don't have an account? " : 'Already have an account? '}
              <button
                type="button"
                className="font-semibold text-primary hover:underline"
                onClick={() => {
                  setMode(isLogin ? 'signup' : 'login')
                  setError('')
                }}
              >
                {isLogin ? 'Create one' : 'Sign in'}
              </button>
            </p>
          )}
        </div>
      </main>
    </div>
  )
}
