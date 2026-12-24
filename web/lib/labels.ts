import type { Source } from './api'

export function repoUrl(input: string) {
  const match = /^https:\/\/github\.com\/([a-z0-9-]+)\/([\w.-]+)\/?$/i.exec(input.trim())
  if (!match) return null
  const repo = match[2].replace(/\.git$/, '')
  if (!repo || repo === '.' || repo === '..' || repo.endsWith('.git')) return null
  return 'https://github.com/' + match[1] + '/' + repo
}

type Range = Pick<Source, 'file_path' | 'start_line' | 'end_line'>

export function parseCitations(answer: string): Range[] {
  return Array.from(answer.matchAll(/\[([^\]:]+):(\d+)-(\d+)\]/g), ([, file_path, start, end]) =>
    ({ file_path, start_line: Number(start), end_line: Number(end) }))
}

export function label(s: Range) {
  return s.file_path + ':' + s.start_line + '-' + s.end_line
}

export function githubLink(url: string, source: Source) {
  const path = source.file_path.replaceAll('\\', '/').split('/').map(encodeURIComponent).join('/')
  return url + '/blob/HEAD/' + path + '#L' + source.start_line + '-L' + source.end_line
}
