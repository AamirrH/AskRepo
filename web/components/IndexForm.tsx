'use client'

import { useRef, useState, type FormEvent } from 'react'
import { useRouter } from 'next/navigation'
import { indexRepo, indexError, type Options } from '../lib/api'
import { repoUrl } from '../lib/labels'
import { Icon, Progress } from './Common'

export function IndexForm({ config }: { config: Options }) {
  const router = useRouter()
  const input = useRef<HTMLInputElement>(null)
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    const repo_url = repoUrl(url)
    if (!repo_url) {
      setError('Only https://github.com/owner/repo URLs are allowed.')
      input.current?.focus()
      return
    }
    setBusy(true)
    setError('')
    try {
      const result = await indexRepo(config, { repo_url })
      const path = new URL(result.repo_url).pathname
      try { sessionStorage.setItem(path, String(result.chunks_indexed)) } catch { /* Optional display only. */ }
      router.push('/r' + path)
    } catch (err) {
      setBusy(false)
      setError(indexError(err))
    }
  }

  return <>
    <form noValidate onSubmit={submit} className="w-full max-w-2xl flex flex-col gap-gutter-sm text-left">
      <div className="flex flex-col sm:flex-row gap-2 rounded-lg border border-border bg-surface p-2 focus-within:border-primary">
        <label htmlFor="repo" className="sr-only">GitHub repository URL</label>
        <input id="repo" ref={input} value={url} disabled={busy} type="url" inputMode="url"
          autoComplete="off" spellCheck={false} placeholder="https://github.com/owner/repo"
          aria-invalid={!!error} aria-describedby={error ? 'error' : undefined}
          onChange={e => { setUrl(e.target.value); setError('') }}
          className="flex-1 min-w-0 bg-transparent px-3 py-3 font-mono text-mono-md placeholder:text-muted focus:outline-none" />
        <button disabled={busy} className="action gap-2 px-5 py-3">Index repo <Icon name="arrow_forward" size={18} /></button>
      </div>
      {error && <div id="error" role="alert" className="min-h-[20px] flex items-center justify-between gap-2 text-body-sm text-error">
        {error}
        {error === 'Something went wrong' && <button className="chip text-label-sm">Retry</button>}
      </div>}
      {busy && <Progress />}
    </form>
    <div className="mt-gutter-md flex flex-wrap items-center justify-center gap-gutter-sm">
      <span className="text-body-sm text-muted mr-1">Try an example</span>
      {['pallets/flask', 'tiangolo/fastapi', 'vercel/next.js'].map(repo =>
        <button className="font-mono text-mono-sm rounded px-2 py-2 text-muted hover:text-text hover:bg-surface aria-pressed:text-primary aria-pressed:bg-amber-tint" key={repo} disabled={busy} aria-pressed={url === 'https://github.com/' + repo}
          onClick={() => { setUrl('https://github.com/' + repo); setError(''); input.current?.focus() }}>
          {repo}
        </button>)}
    </div>
  </>
}
