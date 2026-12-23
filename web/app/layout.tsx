import type { ReactNode } from 'react'
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/jetbrains-mono/400.css'
import '@fontsource/jetbrains-mono/500.css'
import './tokens.css'
import './globals.css'

export const metadata = { title: 'Verbatim — Ask your codebase anything' }
export const dynamic = 'force-dynamic'

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en" className="dark">
    <body className="bg-background text-text font-body antialiased selection:bg-amber-tint selection:text-primary">
      {children}
    </body>
  </html>
}
