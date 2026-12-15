import { act, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RUNS_CHANGED } from './api'
import { App } from './App'
import { parseRoute, parseRunId } from './route'
import { fakeApi } from './test/fakeApi'

afterEach(() => vi.unstubAllGlobals())

function setup(runs: unknown[] = [{ id: 1 }, { id: 2 }]) {
  return fakeApi({
    'GET /info': { version: '0.1.0', journal: '~/.reshelf/journal.db' },
    'GET /runs': runs,
    'GET /presets': [],
  })
}

describe('App shell', () => {
  it('shows the sidebar with version, journal, and run count', async () => {
    setup()
    render(<App />)
    expect(await screen.findByText(/Journal: ~\/.reshelf\/journal.db/)).toBeInTheDocument()
    expect(screen.getByText('v0.1.0')).toBeInTheDocument()
    const history = screen.getByRole('link', { name: /History/ })
    expect(await screen.findByText('2')).toBeInTheDocument()
    expect(history).toHaveTextContent('History2')
  })

  it('starts on New run and switches pages with the hash', async () => {
    setup()
    render(<App />)
    expect(screen.getByRole('heading', { name: 'New run' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'New run' })).toHaveAttribute('aria-current', 'page')

    await act(async () => {
      window.location.hash = '#/history'
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })
    expect(screen.getByRole('heading', { name: 'History' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /History/ })).toHaveAttribute('aria-current', 'page')
  })

  it('refreshes the run count when runs change', async () => {
    let runs = [{ id: 1 }]
    fakeApi({
      'GET /info': { version: '0.1.0', journal: 'j.db' },
      'GET /runs': () => runs,
      'GET /presets': [],
    })
    render(<App />)
    const history = screen.getByRole('link', { name: /History/ })
    await waitFor(() => expect(history).toHaveTextContent('History1'))
    runs = [{ id: 1 }, { id: 2 }]
    await act(async () => {
      window.dispatchEvent(new Event(RUNS_CHANGED))
    })
    await waitFor(() => expect(history).toHaveTextContent('History2'))
  })

  it('says when the server is unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    render(<App />)
    expect(await screen.findByText('Not connected to reshelf')).toBeInTheDocument()
  })
})

describe('parseRoute', () => {
  it.each([
    ['', 'new'],
    ['#/', 'new'],
    ['#/history', 'history'],
    ['#/history/3', 'history'],
    ['#/nonsense', 'new'],
  ])('%s -> %s', (hash, route) => {
    expect(parseRoute(hash)).toBe(route)
  })
})

describe('parseRunId', () => {
  it.each([
    ['#/history/12', 12],
    ['#/history', null],
    ['#/history/abc', null],
    ['#/12', null],
  ])('%s -> %s', (hash, id) => {
    expect(parseRunId(hash)).toBe(id)
  })
})
