import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { IndexForm } from '../components/IndexForm'

const push = vi.fn()
vi.mock('next/navigation', () => ({ useRouter: () => ({ push }) }))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

function submit() {
  render(<IndexForm config={{ mock: false, base: 'http://localhost:8000' }} />)
  fireEvent.click(screen.getByText('pallets/flask'))
  fireEvent.click(screen.getByText('Index repo'))
}

it.each([200, 201])('routes after %i', async status => {
  push.mockClear()
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({
    repo_url: 'https://github.com/pallets/flask', chunks_indexed: 7, already_indexed: status === 200,
  }, { status })))
  submit()
  expect(screen.getByRole('status')).toBeTruthy()
  await waitFor(() => expect(push).toHaveBeenCalledWith('/r/pallets/flask'))
})

it.each([[400, '', "Couldn't clone"], [422, 'Bad URL', 'Bad URL'], [422, [{ msg: 'Invalid' }], 'Invalid']] as const)(
  'displays validation feedback for %i', async (status, detail, message) => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ detail }, { status })))
    submit()
    expect((await screen.findByRole('alert')).textContent).toContain(message)
  })

it('offers network retry', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error()))
  submit()
  expect(await screen.findByText('Retry')).toBeTruthy()
})
