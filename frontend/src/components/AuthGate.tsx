import type { ReactNode } from 'react'
import { Loader2 } from 'lucide-react'
import { AuthPage } from '@/components/AuthPage'
import { useAuth } from '@/lib/auth'

/** Shows the app only when signed in; otherwise the sign-in / sign-up page. */
export function AuthGate({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-muted-foreground">
        <Loader2 className="h-6 w-6 animate-spin" />
      </div>
    )
  }
  return user ? <>{children}</> : <AuthPage />
}
