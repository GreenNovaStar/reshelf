import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError } from './api'
import { errorResponse, fakeApi } from './test/fakeApi'

afterEach(() => vi.unstubAllGlobals())

describe('api client', () => {
  it('posts JSON with the right content type', async () => {
    const { calls, fetchMock } = fakeApi({ 'POST /preview': { ok: true } })
    await api.preview({ source: 'C:/a', dest: 'C:/b', pattern: '{title}' })
    expect(calls[0]).toEqual({
      method: 'POST',
      url: '/preview',
      body: { source: 'C:/a', dest: 'C:/b', pattern: '{title}' },
    })
    const init = fetchMock.mock.calls[0][1] as RequestInit
    expect(init.headers).toEqual({ 'Content-Type': 'application/json' })
  })

  it('encodes folder paths in the query string', async () => {
    const { calls } = fakeApi({ 'GET /fs/list': { folders: [] } })
    await api.listFolders('C:\\Media & Stuff')
    await api.listFolders()
    expect(calls.map((c) => c.url)).toEqual([
      '/fs/list?path=C%3A%5CMedia%20%26%20Stuff',
      '/fs/list',
    ])
  })

  it('undo posts without a body', async () => {
    const { fetchMock } = fakeApi({ 'POST /runs/3/undo': { ok: true } })
    await api.undo(3)
    const init = fetchMock.mock.calls[0][1] as RequestInit
    expect(init.body).toBeUndefined()
  })

  it.each([
    [errorResponse(400, 'Unknown field(s): nope.'), 400, 'Unknown field(s): nope.'],
    [
      errorResponse(409, { message: 'The plan has 1 conflict(s)', plan: {} }),
      409,
      'The plan has 1 conflict(s)',
    ],
    [errorResponse(422, [{ msg: "Input should be 'link'" }]), 422, "Input should be 'link'"],
    [new Response('Invalid host header', { status: 400 }), 400, 'Invalid host header'],
  ])('turns error responses into ApiError (%#)', async (response, status, message) => {
    fakeApi({ 'GET /runs': () => response })
    const error = await api.runs().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(status)
    expect((error as ApiError).message).toBe(message)
  })
})
