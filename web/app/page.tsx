import { Brand, Icon } from '../components/Common'
import { IndexForm } from '../components/IndexForm'
import { CitationExample } from '../components/CitationExample'
import { options } from '../lib/options'

export default function Landing() {
  return <div className="min-h-dvh flex flex-col">
    <header className="border-b border-border">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
        <Brand />
        <a href="https://github.com/AamirrH/Verbatim" target="_blank" rel="noreferrer"
          className="inline-flex items-center gap-1.5 py-2 text-label-md text-muted hover:text-text rounded-sm">
          GitHub <Icon name="open_in_new" />
        </a>
      </div>
    </header>
    <main className="flex-1 flex flex-col justify-center w-full max-w-5xl mx-auto px-4 sm:px-6 py-12 sm:py-16 gap-12 sm:gap-20">
      <section className="flex flex-col items-center text-center">
        <h1 className="font-headline text-display-lg-mobile sm:text-display-lg lg:text-[52px] lg:leading-[60px] tracking-[-0.04em] text-balance">
          Ask your codebase anything.
        </h1>
        <p className="mt-4 mb-8 text-body-md sm:text-lg text-muted text-balance">
          Index a public GitHub repository, ask a question, and trace the<br className="hidden sm:block" /> answer to the exact lines of code.
        </p>
        <IndexForm config={options()} />
      </section>
      <CitationExample />
    </main>
  </div>
}
