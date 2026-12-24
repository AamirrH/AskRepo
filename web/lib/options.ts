import type { Options } from './api'

// Server components pass only these public values to the browser.
export function options(): Options {
  return {
    base: (process.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, ''),
    mock: process.env.VITE_USE_MOCK === 'true',
  }
}
