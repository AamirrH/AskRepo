export type IndexRequest = { repo_url: string; reindex?: boolean }
export type IndexResponse = { repo_url: string; chunks_indexed: number; already_indexed: boolean }
export type AskRequest = { repo_url: string; question: string; k?: number }
export type Source = {
  file_path: string
  start_line: number
  end_line: number
  text: string
  distance: number
}
export type Answer = {
  answer: string
  sources: Source[]
  citations: { verified: number; total: number }
  not_found: boolean
}
export type Options = { base: string; mock: boolean }

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function post<T>(base: string, path: string, body: IndexRequest | AskRequest): Promise<T> {
  const response = await fetch(base + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    const data: { detail?: string | { msg: string }[] } = await response.json().catch(() => ({}))
    const detail = Array.isArray(data.detail) ? data.detail.map(item => item.msg).join(' ') : data.detail
    throw new ApiError(response.status, detail || 'Something went wrong')
  }
  return response.json()
}

export async function indexRepo(options: Options, body: IndexRequest): Promise<IndexResponse> {
  if (options.mock) return (await import('./mock')).index(body)
  return post(options.base, '/repos', body)
}

export async function ask(options: Options, body: AskRequest): Promise<Answer> {
  if (options.mock) return (await import('./mock')).reply(body)
  return post(options.base, '/ask', body)
}

export function indexError(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 422) return error.message
    if (error.status === 400) return "Couldn't clone that repository. Is it public?"
  }
  return 'Something went wrong'
}
