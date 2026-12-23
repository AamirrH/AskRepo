'use client'

import Link from 'next/link'
import { useEffect, useRef, useState } from 'react'
import { ApiError, ask, indexError, indexRepo, type Answer, type Options, type Source } from '../lib/api'
import { AnswerCard } from './AnswerCard'
import { Brand, Icon, Progress } from './Common'
import { SourcePanel } from './SourcePanel'

const suggestions = ['How does authentication work?', 'What are the main entry points?', 'Where is the database connection set up?']
type Turn = { question: string; result: Answer }
type Failure = { question: string; message: string; index: boolean }

export function Workspace({ url, config }: { url: string; config: Options }) {
  const path = new URL(url).pathname
  const [count, setCount] = useState<string | null>(null)
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState('')
  const [indexing, setIndexing] = useState(false)
  const [failure, setFailure] = useState<Failure>()
  const [source, setSource] = useState<Source>()
  const [sheet, setSheet] = useState(false)
  const input = useRef<HTMLTextAreaElement>(null)
  const latest = useRef<HTMLDivElement>(null)
  const busy = !!pending || indexing

  useEffect(() => {
    try { setCount(sessionStorage.getItem(path)) } catch { /* Count is optional. */ }
  }, [path])

  useEffect(() => {
    latest.current?.scrollIntoView?.({ block: 'start' })
  }, [pending, turns, failure])

  async function send(question: string, reindex = false) {
    if (busy || question.length < 3 || question.length > 500) return
    setFailure(undefined)
    if (reindex) {
      setIndexing(true)
      try {
        const result = await indexRepo(config, {repo_url: url})
        setCount(String(result.chunks_indexed))
      } catch (err) {
        setFailure({ question, message: indexError(err), index: true })
        return
      } finally { setIndexing(false) }
    }
    setPending(question)
    setDraft('')
    try {
      const result = await ask(config, { repo_url: url, question, k: 5 })
      setTurns(existing => [...existing, {question, result}])
      setSource(result.sources[0])
    } catch (err) {
      const index = err instanceof ApiError && err.status === 404
      setFailure({ question, index, message: index ? "This repo isn't indexed yet" : 'Something went wrong' })
    } finally { setPending('') }
  }

  function select(item: Source) {
    setSource(item)
    setSheet(window.matchMedia('(max-width: 1023px)').matches)
  }

  return <div className="h-dvh flex flex-col">
    <header className="w-full border-b border-border bg-background sticky top-0 z-20">
      <div className="w-full px-gutter-md sm:px-gutter-lg h-14 flex items-center justify-between gap-gutter-sm">
        <div className="flex items-center gap-gutter-md min-w-0">
          <Brand />
          <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded bg-surface border border-border font-mono text-mono-sm min-w-0">
            <span className="text-primary flex"><Icon name="folder_code" size={15} /></span>
            <span className="truncate" title={path.slice(1)}>{path.slice(1)}</span>
            {count && <><span className="text-border hidden sm:inline">·</span>
              <span className="text-muted hidden sm:inline shrink-0 tabular-nums">{count} {count === '1' ? 'chunk' : 'chunks'} indexed</span></>}
          </div>
        </div>
        <Link href="/" className="inline-flex items-center gap-1.5 text-label-sm text-muted hover:text-text shrink-0 rounded-sm px-2 py-1">
          <Icon name="swap_horiz" />Change repo
        </Link>
      </div>
    </header>
    <main className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-5 grid-rows-1">
      <section aria-label="Conversation" className="lg:col-span-3 min-h-0 flex flex-col lg:border-r border-border">
        <div className="flex-1 overflow-y-auto">
          <div className="p-gutter-md sm:p-gutter-lg flex flex-col gap-gutter-xl max-w-3xl w-full mx-auto">
            {!turns.length && !busy && !failure && <h1 className="text-headline-md">Ask about this repo</h1>}
            {turns.map(({question, result}, i) => <article key={i}
              ref={!busy && !failure && i === turns.length-1 ? latest : undefined}
              className="flex flex-col gap-gutter-md pb-gutter-lg border-b border-border scroll-mt-gutter-lg">
              <h2 className="text-title-sm whitespace-pre-wrap break-words">{question}</h2>
              <AnswerCard result={result} select={select} />
            </article>)}
            {busy && <div ref={latest} role="status" className="flex flex-col gap-4">
              {indexing ? <Progress /> : <>
                <p className="text-title-sm break-words">{pending}</p><span className="sr-only">Finding answers</span>
                <div className="animate-pulse rounded h-4 bg-surface-elevated" />
                <div className="animate-pulse rounded h-4 w-2/3 bg-surface-elevated" />
              </>}
            </div>}
            {failure && <div ref={latest} role="alert" className="p-4 bg-surface border border-border rounded text-body-sm">
              <p className="break-words">{failure.question}</p>
              <div className="flex items-center justify-between gap-2 mt-2 text-error">{failure.message}
                <button className="chip" onClick={() => send(failure.question, failure.index)}>{failure.index ? 'Index' : 'Retry'}</button>
              </div>
            </div>}
            {!busy && <div className="flex flex-col gap-2">
              <span className="text-label-sm text-muted">Suggested questions</span>
              <div className="flex flex-wrap gap-2">
                {suggestions.slice(0, turns.length ? 2 : 3).map(q =>
                  <button key={q} className="chip text-body-sm" onClick={() => {setDraft(q); input.current?.focus()}}>{q}</button>)}
              </div>
            </div>}
          </div>
        </div>
        <div className="bg-background border-t border-border p-gutter-md sm:px-gutter-lg">
          <form className="max-w-3xl mx-auto flex items-end gap-gutter-sm"
            onSubmit={e => {e.preventDefault(); void send(draft.trim())}}>
            <textarea ref={input} aria-label="Ask about this repo" placeholder="Ask about this repo..."
              className="field resize-none py-2.5 text-body-md" required minLength={3} maxLength={500}
              rows={Math.min(5, draft.split('\n').length)} value={draft}
              onChange={e => setDraft(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  e.currentTarget.form?.requestSubmit()
                }
              }} />
            <button className="action px-4 py-2.5" disabled={busy}>Ask</button>
          </form>
        </div>
      </section>
      <SourcePanel mock={config.mock} url={url} source={source} sheet={sheet} close={() => setSheet(false)} />
    </main>
  </div>
}
