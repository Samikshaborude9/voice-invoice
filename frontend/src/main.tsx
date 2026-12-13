import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ThemeProvider } from 'next-themes'
import './index.css'
import App from "./App.tsx"
import { AuthGate } from "./components/AuthGate.tsx"
import { AuthProvider } from "./lib/auth.tsx"
import { ConfirmProvider } from "./components/ConfirmDialog.tsx"
import { Toaster } from "./components/ui/sonner.tsx"

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <ConfirmProvider>
        <AuthProvider>
          <AuthGate>
            <App />
          </AuthGate>
        </AuthProvider>
      </ConfirmProvider>
      {/* top-center keeps toasts clear of the floating assistant button (bottom-right) */}
      <Toaster position="top-center" richColors closeButton />
    </ThemeProvider>
  </StrictMode>,
)
