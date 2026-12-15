import { vi } from 'vitest'

export interface FakeCall {
  method: string
  url: string
  body: unknown
}

type Handler = (call: FakeCall) => unknown

/**
 * Replace fetch with canned responses keyed by "METHOD /path" (query strings ignored).
 * A handler may return a value (sent as 200 JSON) or a Response for errors.
 */
export function fakeApi(routes: Record<string, Handler | unknown>) {
  const calls: FakeCall[] = []
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const method = init?.method ?? 'GET'
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined
    const call = { method, url, body }
    calls.push(call)
    const key = `${method} ${url.split('?')[0]}`
    if (!(key in routes))
      return new Response(JSON.stringify({ detail: 'Not Found' }), { status: 404 })
    const route = routes[key]
    const result = typeof route === 'function' ? (route as Handler)(call) : route
    if (result instanceof Response) return result
    return new Response(JSON.stringify(result), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    })
  })
  vi.stubGlobal('fetch', fetchMock)
  return { calls, fetchMock }
}

export function errorResponse(status: number, detail: unknown): Response {
  return new Response(JSON.stringify({ detail }), { status })
}
