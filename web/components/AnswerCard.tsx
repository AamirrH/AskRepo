import { useState } from 'react'
import Markdown from 'react-markdown'
import type { Answer, Source } from '../lib/api'
import { label, parseCitations } from '../lib/labels'
import { Icon } from './Common'

type Props = { selected?: Source; result: Answer; select: (source: Source) => void }

function Context({ result, select }: Props) {
  const [distance, setDistance] = useState(false)
  const [open, setOpen] = useState(false)
  const cited = parseCitations(result.answer).map(label)
  const title = result.not_found ? 'Closest matches' : 'Retrieved context'
  return <div className="rounded bg-surface border border-border">
    <div className="flex items-center gap-3 pr-3.5 min-h-[38px]">
      <button aria-expanded={open} onClick={() => setOpen(!open)}
        className="flex-1 px-3.5 py-2.5 text-left text-label-sm text-muted hover:text-text">
        {title} ({result.sources.length})
      </button>
      <button aria-pressed={distance} onClick={() => { setDistance(!distance); setOpen(true) }}
        className="text-label-sm text-muted hover:text-primary px-1">
        {distance ? 'Hide' : 'Show'} distance
      </button>
      <button aria-label={open ? 'Collapse sources' : 'Expand sources'} onClick={() => setOpen(!open)}
        className={'flex text-muted ' + (open ? 'rotate-180' : '')}><Icon name="expand_more" size={18} /></button>
    </div>
    {open && <div className="px-3.5 pb-3 pt-1 border-t border-border flex flex-col gap-1.5">
      {result.sources.map((s,i) => <button key={i} onClick={() => select(s)}
        className="text-left px-2.5 py-1.5 rounded-sm hover:bg-surface-elevated flex items-center justify-between gap-2 font-mono text-mono-sm text-muted">
        <span className={'break-all ' + (cited.includes(label(s)) ? 'text-primary' : '')}>{label(s)}</span>
        {distance && <span className="tabular-nums">{s.distance.toFixed(3)}</span>}
      </button>)}
    </div>}
  </div>
}

// Tokenize text nodes only. Code blocks and existing Markdown links stay literal.
type TextNode = { type: string; value?: string; children?: TextNode[]; data?: object }

function citationNodes() {
  return function visit(node: TextNode): void {
    if (!node.children || node.type === 'link' || node.type === 'linkReference') return
    node.children = node.children.flatMap(child => {
      if (child.type !== 'text' || !child.value) {
        visit(child)
        return [child]
      }
      const parts: TextNode[] = []
      let cursor = 0
      for (const match of child.value.matchAll(/\[([^\]:]+):(\d+)-(\d+)\]/g)) {
        parts.push({ type: 'text', value: child.value.slice(cursor, match.index) })
        parts.push({ type: 'citation', data: { hName: 'span', hProperties: { className: ['citation'] },
          hChildren: [{ type: 'text', value: match[0] }] } })
        cursor = match.index + match[0].length
      }
      parts.push({ type: 'text', value: child.value.slice(cursor) })
      return parts
    })
  }
}

export function AnswerCard({ result, select, selected }: Props) {
  const { verified, total } = result.citations
  const warning = verified < total
  if (result.not_found) return <div className="p-4 rounded bg-surface-elevated border border-border flex flex-col gap-3">
    <p className="text-body-md">{result.answer}</p>
    <Context result={result} select={select} />
  </div>
  return <>
    <div className="markdown text-body-md leading-relaxed flex flex-col gap-3 [overflow-wrap:anywhere]">
      <Markdown skipHtml remarkPlugins={[citationNodes]} components={{
        img: () => null,
        span({ children, className }) {
          if (className !== 'citation') return <span>{children}</span>
          const [ref] = parseCitations(String(children))
          if (!ref) return <span>{children}</span>
          const source = result.sources.find(s => label(s) === label(ref))
          return <button aria-pressed={source ? selected === source : undefined} disabled={!source} onClick={() => source && select(source)}
            title={source ? 'Inspect source' : 'Unverified citation'}
            className={'inline-flex max-w-full break-all px-1.5 py-0.5 mx-0.5 rounded-sm border font-mono text-mono-sm transition-colors duration-state-change ease-state-change ' +
              (source ? 'bg-amber-tint border-primary/40 text-primary hover:border-primary aria-pressed:border-primary aria-pressed:bg-primary aria-pressed:text-on-primary' : 'text-warning border-warning disabled:opacity-100')}>
            {label(ref)}
          </button>
        },
      }}>{result.answer}</Markdown>
    </div>
    <div className={'flex items-center gap-1.5 text-label-sm ' + (warning ? 'text-warning' : 'text-success')}>
      {warning && <Icon name="warning" />}
      {warning ? 'Warning: ' : '✓ '}{verified}/{total} citations verified
    </div>
    <Context result={result} select={select} />
  </>
}
