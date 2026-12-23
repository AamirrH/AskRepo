import { cleanup, render, screen, fireEvent } from '@testing-library/react'
import { afterEach, it, expect, vi } from 'vitest'
import { AnswerCard } from '../components/AnswerCard'
import type { Answer } from '../lib/api'

afterEach(cleanup)

const source = {file_path: 'app.py', start_line: 1, end_line: 2, text: 'pass', distance: 0.123}
const result: Answer = {
  answer: '**Hello** [app.py:1-2] [app.py:1-3].', sources: [source],
  citations: {verified: 1, total: 2}, not_found: false,
}

it('renders markdown with exact, interactive source matches only', () => {
  const select = vi.fn()
  render(<AnswerCard result={result} select={select} />)
  expect(screen.getByText('Hello').tagName).toBe('STRONG')
  fireEvent.click(screen.getByText('app.py:1-3'))
  expect(select).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('app.py:1-2'))
  expect(select).toHaveBeenCalledWith(source)
  expect(screen.getByText(/Warning: 1\/2/)).toBeTruthy()
  fireEvent.click(screen.getByText('Show distance'))
  expect(screen.getByText('0.123')).toBeTruthy()
})
it('keeps closest matches available after abstention', () => {
  render(<AnswerCard result={{...result, not_found:true}} select={vi.fn()} />)
  fireEvent.click(screen.getByText('Closest matches (1)'))
  expect(screen.getByText('app.py:1-2')).toBeTruthy()
})


it('shows the exact verified label', () => {
  render(<AnswerCard result={{...result, answer:'See [app.py:1-2]', citations:{verified:1,total:1}}} select={vi.fn()} />)
  expect(screen.getByText('✓ 1/1 citations verified')).toBeTruthy()
})
