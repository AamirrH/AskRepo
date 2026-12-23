import { useEffect, useRef } from 'react'
import type { Source } from '../lib/api'
import { githubLink } from '../lib/labels'
import { Icon } from './Common'
import { Code } from './Code'

type Props = { mock: boolean; url: string; source?: Source; sheet: boolean; close: () => void }

export function SourcePanel({ mock, url, source, sheet, close }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 1024px)')
    const sync = () => {
      if (sheet && !desktop.matches) dialog.current?.showModal()
      else if (dialog.current?.open) dialog.current.close()
    }
    sync()
    desktop.addEventListener('change', sync)
    return () => desktop.removeEventListener('change', sync)
  }, [sheet])

  const panel = source ? <>
    <div className="px-gutter-md py-3 border-b border-border flex items-center justify-between gap-2 flex-wrap">
      <div className="flex items-center gap-2 min-w-0 flex-1 font-mono text-mono-sm">
        <span className="flex text-primary"><Icon name="description" /></span>
        <span title={source.file_path} className="truncate">{source.file_path}</span>
        <span className="text-primary shrink-0 tabular-nums">L{source.start_line}â€“{source.end_line}</span>
      </div>
      <a href={githubLink(url, source)} target="_blank" rel="noreferrer"
        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-border bg-background text-label-sm hover:border-muted shrink-0">
        Open on GitHub <span className="flex text-muted"><Icon name="open_in_new" size={14} /></span>
      </a>
    </div>
    <Code source={source} preview={mock && source.file_path === 'src/db.py'} />
  </> : <p className="p-gutter-md text-body-sm text-muted">Select a citation to inspect its source.</p>

  return <>
    <aside aria-label="Source inspector" className="hidden lg:flex lg:col-span-2 min-h-0 bg-surface flex-col">
      {panel}
    </aside>
    <dialog ref={dialog} aria-label="Source inspector" onClose={close}
      className="sheet m-0 mt-auto w-full max-w-none bg-surface text-text rounded-t-lg border border-border">
      {sheet && <div className="h-[60dvh] flex flex-col">
        <button aria-label="Close source" onClick={close} className="self-end p-2 flex"><Icon name="close" /></button>
        {panel}
      </div>}
    </dialog>
  </>
}
