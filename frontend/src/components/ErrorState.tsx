import { useState } from 'react'
import { AlertCircle, Loader2, RotateCw } from 'lucide-react'
import { Button } from '@/components/ui/button'

/** A load failure that says what went wrong and offers a way out, instead of a dead end. */
export function ErrorState({ title = 'Could not load this page', message, onRetry }: { title?: string; message: string; onRetry: () => unknown }) {
  const [retrying, setRetrying] = useState(false)
  const retry = async () => {
    setRetrying(true)
    try {
      await onRetry()
    } finally {
      setRetrying(false)
    }
  }
  return (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-red-900 dark:border-red-900 dark:bg-red-950/40 dark:text-red-100">
      <AlertCircle className="h-8 w-8" />
      <div>
        <p className="font-semibold">{title}</p>
        <p className="mt-1 text-sm opacity-80">{message}</p>
      </div>
      <Button variant="outline" className="h-10" onClick={() => void retry()} disabled={retrying}>
        {retrying ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RotateCw className="mr-2 h-4 w-4" />}
        Try again
      </Button>
    </div>
  )
}
