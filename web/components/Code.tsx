import { useEffect, useState } from 'react'
import type { ThemedToken } from 'shiki'
import type { Source } from '../lib/api'

const languages: Record<string, import('shiki').BundledLanguage> = {
  py: 'python', ts: 'typescript', js: 'javascript', jsx: 'jsx', tsx: 'tsx', md: 'markdown',
  rs: 'rust', go: 'go', java: 'java', rb: 'ruby', html: 'html', json: 'json', css: 'css',
  sql: 'sql', sh: 'bash', yml: 'yaml', yaml: 'yaml', c: 'c', cpp: 'cpp', cs: 'csharp',
}

async function highlight(source: Source) {
  const { codeToTokens } = await import('shiki')
  const lang = languages[source.file_path.split('.').pop()?.toLowerCase() || ''] || 'text'
  const result = await codeToTokens(source.text.replace(/\r?\n$/, ''), {
    lang,
    theme: {
      name: 'verbatim', type: 'dark', bg: '#12151A', fg: '#E6E8EB',
      settings: [
        { scope: ['keyword', 'storage', 'constant.numeric'], settings: { foreground: '#F5B544' } },
        { scope: ['string', 'comment'], settings: { foreground: '#8B93A0' } },
        { scope: ['constant.language'], settings: { foreground: '#3FB950' } },
      ],
    },
  })
  return result.tokens
}

export function Code({ source, preview }: { source: Source; preview: boolean }) {
  const [highlighted, setHighlighted] = useState<{ source: Source; lines: ThemedToken[][] }>()
  useEffect(() => {
    let active = true
    highlight(source).then(lines => {
      if (active) setHighlighted({ source, lines })
    }).catch(() => { /* Keep the plain text for unsupported languages. */ })
    return () => { active = false }
  }, [source])

  const lines = source.text.replace(/\r?\n$/, '').split(/\r?\n/)
  return <div className="flex-1 overflow-auto p-gutter-md font-mono text-mono-md leading-6" tabIndex={0}>
    <div className="min-w-max">
      {/* Only the Stitch fixture supplies these two surrounding lines. */}
      {preview && ['# Database engine configuration', ''].map((line, i) =>
        <div key={i} className="flex gap-4 px-2 text-muted">
          <span className="w-8 text-right select-none tabular-nums">{39+i}</span>{line}
        </div>)}
      {lines.map((line, i) => {
        const number = source.start_line + i
        const tokens = highlighted?.source === source && highlighted.lines[i]
        return <div key={number} className="flex gap-4 px-2 bg-amber-tint border-l-2 border-primary">
          <span className="min-w-8 text-right select-none text-primary tabular-nums">{number}</span>
          <code className={preview ? 'font-mono' : 'whitespace-pre font-mono'}>{tokens ? tokens.map((token, index) =>
            <span key={index} style={{ color: token.color }}>{token.content}</span>) : line}</code>
        </div>
      })}
    </div>
  </div>
}
