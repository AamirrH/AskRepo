import Link from 'next/link'

export function Icon({ name, size = 16 }: { name: string; size?: number }) {
  return <span className="symbol" style={{ fontSize: size }} aria-hidden="true">{name}</span>
}

export function Brand() {
  return <Link href="/" className="inline-flex shrink-0 items-center gap-2 font-headline text-title-sm rounded-sm">
    <span className="w-4 text-center text-primary" aria-hidden="true">❝</span> Verbatim
  </Link>
}

export function Progress() {
  return <div role="status" className="mt-2 p-3.5 rounded bg-surface border border-border flex flex-col gap-2">
    <div className="w-full h-1.5 rounded-full bg-border overflow-hidden">
      <div className="progress w-1/3 h-full bg-primary rounded-full" />
    </div>
    <p className="text-body-sm text-muted">Indexing. Large repos can take a minute.</p>
  </div>
}
