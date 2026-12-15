import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Run, RunDetail } from '../api'
import { errorResponse, fakeApi, type FakeCall } from '../test/fakeApi'
import { HistoryPage } from './HistoryPage'

afterEach(() => vi.unstubAllGlobals())

function run(id: number, overrides: Partial<Run> = {}): Run {
  return {
    id,
    created_at: '2026-12-14T20:52:00+00:00',
    mode: 'link',
    source_root: 'D:\\Downloads\\TV',
    dest_root: 'D:\\Media\\TV',
    preset: 'plex',
    pattern: '{show}.S{season}E{episode}*',
    status: 'applied',
    files: 2,
    ...overrides,
  }
}

function detail(base: Run, states: RunDetail['operations'][number]['state'][]): RunDetail {
  return {
    ...base,
    operations: states.map((state, i) => ({
      source: `D:\\Downloads\\TV\\f${i}.mkv`,
      target: `D:\\Media\\TV\\Show\\Season 01\\Show - s01e0${i + 1}.mkv`,
      state,
      error:
        state === 'undo_failed' ? 'the original is gone, so this is the only copy; kept it' : null,
    })),
  }
}

async function goTo(hash: string) {
  await act(async () => {
    window.location.hash = hash
    window.dispatchEvent(new HashChangeEvent('hashchange'))
  })
}

describe('HistoryPage', () => {
  it('shows an empty state when there are no runs', async () => {
    fakeApi({ 'GET /runs': [] })
    render(<HistoryPage />)
    expect(await screen.findByText(/No runs yet/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'New run' })).toHaveAttribute('href', '#/')
  })

  it('lists runs newest first and shows the latest by default', async () => {
    const runs = [
      run(3, { status: 'partially_undone' }),
      run(2, { mode: 'copy', status: 'undone' }),
    ]
    fakeApi({
      'GET /runs': runs,
      'GET /runs/3': detail(runs[0], ['undone', 'undo_failed']),
      'GET /runs/2': detail(runs[1], ['undone', 'undone']),
    })
    render(<HistoryPage />)
    const list = await screen.findByRole('navigation', { name: 'Runs' })
    const items = within(list).getAllByRole('link')
    expect(items.map((i) => i.textContent)).toEqual([
      expect.stringContaining('Run 3partially undone'),
      expect.stringContaining('Run 2undone'),
    ])
    expect(items[1]).toHaveTextContent('copy · 2 files')

    const panel = await screen.findByRole('region', { name: 'Run 3' })
    expect(within(panel).getByText('1 file was kept for safety.')).toBeInTheDocument()
    expect(
      within(panel).getByText('kept: the original is gone, so this is the only copy; kept it'),
    ).toBeInTheDocument()
    expect(within(panel).getByText('removed')).toBeInTheDocument()
    expect(within(panel).getByRole('button', { name: 'Retry undo' })).toBeInTheDocument()
    expect(within(panel).getByText('Plex · link mode')).toBeInTheDocument()
  })

  it('opens the run in the address', async () => {
    const runs = [run(3), run(2, { status: 'undone' })]
    fakeApi({
      'GET /runs': runs,
      'GET /runs/3': detail(runs[0], ['done', 'done']),
      'GET /runs/2': detail(runs[1], ['undone', 'undone']),
    })
    await goTo('#/history/2')
    render(<HistoryPage />)
    const panel = await screen.findByRole('region', { name: 'Run 2' })
    expect(within(panel).queryByRole('button', { name: /Undo/ })).not.toBeInTheDocument()

    await goTo('#/history/3')
    expect(await screen.findByRole('region', { name: 'Run 3' })).toBeInTheDocument()
  })

  it('undoes a run after confirming and refreshes', async () => {
    let current = run(4)
    const { calls } = fakeApi({
      'GET /runs': () => [current],
      'GET /runs/4': () => detail(current, current.status === 'undone' ? ['undone'] : ['done']),
      'POST /runs/4/undo': () => {
        current = { ...current, status: 'undone' }
        return { run_id: 4, undone: 1, ok: true, problems: [] }
      },
    })
    const user = userEvent.setup()
    render(<HistoryPage />)
    const panel = await screen.findByRole('region', { name: 'Run 4' })
    expect(within(panel).getByText('in library')).toBeInTheDocument()
    await user.click(within(panel).getByRole('button', { name: 'Undo' }))
    const dialog = screen.getByRole('alertdialog', { name: 'Undo run 4?' })
    expect(dialog).toHaveTextContent('Your originals are not touched.')
    await user.click(within(dialog).getByRole('button', { name: 'Undo' }))

    expect(await screen.findByText('Undid 1 file.')).toBeInTheDocument()
    expect(await within(panel).findByText('removed')).toBeInTheDocument()
    expect(calls.filter((c: FakeCall) => c.method === 'POST').map((c) => c.url)).toEqual([
      '/runs/4/undo',
    ])
    const list = screen.getByRole('navigation', { name: 'Runs' })
    expect(await within(list).findByText('undone')).toBeInTheDocument()
  })

  it('explains runs that stopped early', async () => {
    const failedRun = run(5, { status: 'failed' })
    const failed = detail(failedRun, ['done', 'failed'])
    failed.operations[1].error = 'Access is denied'
    fakeApi({ 'GET /runs': [failedRun], 'GET /runs/5': failed })
    render(<HistoryPage />)
    expect(await screen.findByText(/This run stopped early: Access is denied/)).toBeInTheDocument()
    expect(screen.getByText('failed: Access is denied')).toBeInTheDocument()
  })

  it('shows errors loading runs', async () => {
    fakeApi({ 'GET /runs': () => errorResponse(500, 'boom') })
    render(<HistoryPage />)
    expect(await screen.findByText('boom')).toBeInTheDocument()
  })
})
