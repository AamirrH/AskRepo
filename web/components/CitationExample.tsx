'use client'

import { useState } from 'react'
import { Icon } from './Common'

const limits = [
  { line: 108, name: 'MAX_FILES', value: '3000', description: '3,000 files' },
  { line: 109, name: 'MAX_CHUNKS', value: '12000', description: '12,000 chunks' },
]

export function CitationExample() {
  const [selected, setSelected] = useState(limits[0].line)

  return <section aria-label="How it works" className="rounded-lg border border-border overflow-hidden grid md:grid-cols-2">
    <div className="p-5 sm:p-8">
      <h2 className="text-title-sm mb-4">How much code can Verbatim index?</h2>
      <p className="text-body-md text-muted mb-2">Each repository can have up to</p>
      {limits.map(({ line, description }) =>
        <div key={line} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-1">
          <span className="min-w-28 text-body-md">{description}</span>
          <button aria-pressed={selected === line} aria-controls="example-source"
            onClick={() => setSelected(line)}
            className="inline-flex items-center gap-1 rounded-sm px-2 py-1.5 font-mono text-mono-sm border border-border text-muted hover:text-primary aria-pressed:text-primary aria-pressed:bg-amber-tint aria-pressed:border-primary/40">
            <Icon name="code" />ingest.py:{line}
          </button>
        </div>)}
    </div>
    <div id="example-source" className="bg-surface border-t md:border-t-0 md:border-l border-border flex flex-col">
      <div className="flex items-center gap-2 px-5 py-3 border-b border-border font-mono text-mono-sm text-muted">
        <Icon name="description" />ingestion/ingest.py
      </div>
      <div className="my-auto py-5 font-mono text-mono-md">
        {limits.map(({ line, name, value }) =>
          <div key={line} className={'flex gap-5 px-5 py-1.5 border-l-2 ' +
            (selected === line ? 'border-primary bg-amber-tint' : 'border-transparent')}>
            <span className={selected === line ? 'text-primary' : 'text-muted'}>{line}</span>
            <code>{name} <span className="text-muted">=</span> <span className="text-primary">{value}</span></code>
          </div>)}
      </div>
    </div>
  </section>
}
