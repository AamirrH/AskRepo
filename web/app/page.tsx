import { Brand, Icon } from '../components/Common'
import { IndexForm } from '../components/IndexForm'
import { options } from '../lib/options'

const steps = [
  ['folder_zip', 'Index', 'Point Verbatim at any public GitHub repository. Source files are chunked with exact start and end line numbers.'],
  ['terminal', 'Ask', 'Query architecture, auth flows, or specific helpers in plain English. Every claim is grounded in retrieved chunks.'],
  ['verified', 'Verify', 'Click any inline citation chip to inspect the exact highlighted lines in context or jump straight to GitHub.'],
]

export default function Landing() {
  return <div className="min-h-screen flex flex-col">
    <header className="w-full border-b border-border">
      <div className="max-w-5xl mx-auto px-gutter-md sm:px-page-margin h-14 flex items-center justify-between gap-gutter-md">
        <Brand />
        <a href="https://github.com/AamirrH/Verbatim" target="_blank" rel="noreferrer"
          className="inline-flex items-center gap-1.5 text-label-md text-muted hover:text-text rounded-sm">
          GitHub <Icon name="open_in_new" />
        </a>
      </div>
    </header>
    <main className="flex-1 flex flex-col justify-between">
      <section className="w-full max-w-3xl mx-auto px-gutter-md sm:px-page-margin pt-16 sm:pt-24 pb-12 sm:pb-16 flex flex-col items-center text-center">
        <h1 className="font-headline text-display-lg-mobile sm:text-display-lg text-balance mb-gutter-xl">
          <span className="block">Ask your codebase anything.</span>
          <span className="block text-muted mt-1">Get answers quoted verbatim, with file and line citations.</span>
        </h1>
        <IndexForm config={options()} />
      </section>
      <section aria-label="How it works" className="w-full max-w-5xl mx-auto px-gutter-md sm:px-page-margin pb-16">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md items-stretch">
          {steps.map(([icon, title, body]) => <article key={title} className="h-full p-5 rounded bg-surface border border-border flex flex-col gap-2">
            <div className="flex items-center gap-2 text-primary">
              <Icon name={icon} size={18} /><h2 className="text-title-sm text-text">{title}</h2>
            </div>
            <p className="text-body-sm text-muted text-pretty">{body}</p>
          </article>)}
        </div>
      </section>
    </main>
    <footer className="w-full border-t border-border">
      <p className="max-w-5xl mx-auto px-gutter-md sm:px-page-margin py-4 text-body-sm text-muted">
        Verbatim — grounded codebase Q&amp;A with verifiable file and line citations.
      </p>
    </footer>
  </div>
}
