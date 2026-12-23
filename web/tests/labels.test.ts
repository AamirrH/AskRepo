import { describe, it, expect } from 'vitest'
import { githubLink, parseCitations, repoUrl } from '../lib/labels'

describe('repository URLs', () => {
  it.each(['http://github.com/u/r','https://169.254.169.254/a/b','https://github.com.evil/a/b',
    'https://github.com/u/r/tree/main','https://github.com/u/..','https://github.com/u/.git'])('rejects %s', value => {
    expect(repoUrl(value)).toBeNull()
  })
  it('uses the same canonical URL as FastAPI', () => {
    expect(repoUrl(' https://github.com/u/app.js.git/ ')).toBe('https://github.com/u/app.js')
  })
})

it('preserves duplicate source spans in order', () => {
  const ref = { file_path: 'lib/x.ts', start_line: 2, end_line: 9 }
  expect(parseCitations('[lib/x.ts:2-9] + [lib/x.ts:2-9]')).toEqual([ref, ref])
})
it.each(['', '[bad:x-9]', '[bad:2]', 'a:1-3', '[a:b:1-3]'])('ignores %s', value => {
  expect(parseCitations(value)).toEqual([])
})
it('encodes path segments and converts Windows paths', () => {
  expect(githubLink('https://github.com/a/b', { file_path: 'a\\x #.py', start_line: 3, end_line: 4, text: '', distance: 0 }))
    .toBe('https://github.com/a/b/blob/HEAD/a/x%20%23.py#L3-L4')
})
