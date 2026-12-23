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
      <div className="w-full px-gutter-md sm:px-gutter-lg py-3 sm:py-0 sm:h-14 flex flex-wrap items-center justify-between gap-gutter-sm">
        <div className="contents sm:flex sm:items-center sm:gap-gutter-md min-w-0">
          <Brand />
          <div className="order-last sm:order-none w-full sm:w-auto inline-flex items-center gap-2 px-2.5 py-1 rounded bg-surface border border-border font-mono text-mono-sm min-w-0">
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
        <div className="flex-1 overflow-y-auto flex flex-col">
          <div className={'p-gutter-md sm:p-gutter-xl flex flex-col gap-gutter-xl w-full mx-auto shrink-0 ' +
            (!turns.length && !busy && !failure ? 'my-auto max-w-xl' : 'max-w-3xl')}>
            {!turns.length && !busy && !failure && <div>
              <h1 className="text-headline-md sm:text-display-lg-mobile">Ask about this repo</h1>
              <p className="mt-2 text-muted text-body-md">Choose a question to edit or write your own below.</p>
            </div>}
            {turns.map(({question, result}, i) => <article key={i}
              ref={!busy && !failure && i === turns.length-1 ? latest : undefined}
              className="flex flex-col gap-gutter-md pb-gutter-lg border-b border-border scroll-mt-gutter-lg">
              <h2 className="text-lg sm:text-xl font-semibold tracking-tight whitespace-pre-wrap [overflow-wrap:anywhere]">{question}</h2>
              <AnswerCard selected={source} result={result} select={select} />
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
            {!busy && !failure && !turns.length && <div className="divide-y divide-border border-y border-border">
              {suggestions.map((q, i) =>
                <button key={q} className="group w-full flex items-center gap-3 text-left py-4 text-body-md hover:text-primary"
                  onClick={() => { setDraft(q); input.current?.focus() }}>
                  <span className="flex text-primary"><Icon name={['lock', 'account_tree', 'database'][i]} size={18} /></span>
                  <span className="flex-1">{q}</span>
                  <span className="flex text-muted group-hover:text-primary"><Icon name="south_west" /></span>
                </button>)}
            </div>}
          </div>
        </div>
        <div className="p-gutter-md sm:px-gutter-xl sm:pb-gutter-lg">
          <form className="max-w-3xl mx-auto flex items-end gap-2 bg-surface border border-border rounded-lg p-2 focus-within:border-primary"
            onSubmit={e => {e.preventDefault(); void send(draft.trim())}}>
            <textarea ref={input} aria-label="Ask about this repo" placeholder="Ask about this repo..."
              className="flex-1 min-w-0 bg-transparent resize-none px-2 py-2.5 text-base sm:text-body-md placeholder:text-muted focus:outline-none" required minLength={3} maxLength={500}
              rows={Math.min(5, draft.split('\n').length)} value={draft}
              onChange={e => setDraft(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  e.currentTarget.form?.requestSubmit()
                }
              }} />
            <button className="action gap-2 px-4 py-3" disabled={busy || draft.trim().length < 3}>Ask <Icon name="keyboard_return" /></button>
          </form>
          <p className="hidden sm:block text-center mt-2 text-label-sm text-muted">Enter to ask · Shift + Enter for a new line</p>
        </div>
      </section>
      <SourcePanel mock={config.mock} url={url} source={source} sheet={sheet} close={() => setSheet(false)} />
    </main>
  </div>
}
