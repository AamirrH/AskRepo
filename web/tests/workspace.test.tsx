import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { Workspace } from '../components/Workspace'

const url = 'https://github.com/test/repo'
const success = () => Response.json({
  answer: "I couldn't find this in the repository.",
  citations: {verified: 0, total: 0}, not_found: true, sources: [],
})

beforeEach(() => {
  vi.stubGlobal('matchMedia', () => ({matches: true, addEventListener() {}, removeEventListener() {}}))
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

function submit() {
  render(<Workspace url={url} config={{base: 'http://localhost:8000', mock:false}} />)
  const input = screen.getByLabelText('Ask about this repo')
  fireEvent.change(input, {target: {value: 'Find the handler'}})
  fireEvent.keyDown(input, {key:'Enter', shiftKey:true})
  expect(fetch).not.toHaveBeenCalled()
  fireEvent.keyDown(input, {key:'Enter'})
  expect(screen.getByRole('status')).toBeTruthy()
}

it('indexes after 404 and resubmits the original question once', async () => {
  const post = vi.fn()
    .mockResolvedValueOnce(Response.json({}, {status:404}))
    .mockResolvedValueOnce(Response.json({repo_url:url, chunks_indexed: 9}, {status:201}))
    .mockResolvedValueOnce(success())
  vi.stubGlobal('fetch', post)
  submit()
  expect(await screen.findByText("This repo isn't indexed yet")).toBeTruthy()
  fireEvent.click(screen.getByText('Index'))
  expect(await screen.findByText('Closest matches (0)')).toBeTruthy()
  expect(post.mock.calls.map(call => new URL(call[0]).pathname)).toEqual(['/ask', '/repos', '/ask'])
  expect(post.mock.calls[0][1].body).toEqual(post.mock.calls[2][1].body)
})

it('keeps a single turn when retrying after a service failure', async () => {
  const post = vi.fn().mockResolvedValueOnce(Response.json({}, {status:502})).mockResolvedValueOnce(success())
  vi.stubGlobal('fetch', post)
  submit()
  expect(await screen.findByText('Something went wrong')).toBeTruthy()
  fireEvent.click(screen.getByText('Retry'))
  expect(await screen.findByText('Closest matches (0)')).toBeTruthy()
  expect(screen.getAllByRole('article')).toHaveLength(1)
})
