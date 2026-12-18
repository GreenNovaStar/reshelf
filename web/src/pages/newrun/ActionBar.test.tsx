import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ApplyRequest, Plan } from '../../api'
import { errorResponse, fakeApi } from '../../test/fakeApi'
import { samplePlan } from '../../test/plans'
import { ActionBar } from './ActionBar'
import { blockedReason, files } from './actions'

afterEach(() => vi.unstubAllGlobals())

const REQUEST: ApplyRequest = {
  source: 'D:\\Downloads\\TV',
  dest: 'D:\\Media\\TV',
  pattern: '{show}.S{season}E{episode}*',
  regex: false,
  preset: 'plex',
  mode: 'link',
}

/** A button inside the open confirmation dialog. */
function inDialog(name: string) {
  return within(screen.getByRole('alertdialog')).getByRole('button', { name })
}

function renderBar(plan: Plan | null = samplePlan(), request: ApplyRequest | null = REQUEST) {
  const onChanged = vi.fn()
  render(<ActionBar request={request} plan={plan} loading={false} onChanged={onChanged} />)
  return { onChanged, user: userEvent.setup() }
}

describe('ActionBar', () => {
  it('names the action and asks before applying', async () => {
    const { calls } = fakeApi({ 'POST /apply': { run_id: 4, done: 3, ok: true, error: null } })
    const { user, onChanged } = renderBar()
    await user.click(screen.getByRole('button', { name: 'Link 3 files' }))
    const dialog = screen.getByRole('alertdialog', { name: 'Link 3 files?' })
    expect(dialog).toHaveTextContent('D:\\Downloads\\TV')
    expect(dialog).toHaveTextContent('hardlinks')
    expect(calls).toHaveLength(0)

    await user.click(within(dialog).getByRole('button', { name: 'Link 3 files' }))
    expect(await screen.findByText('Run 4: 3 files linked.')).toBeInTheDocument()
    expect(calls[0]).toEqual({ method: 'POST', url: '/apply', body: REQUEST })
    expect(onChanged).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('link', { name: 'View in History' })).toHaveAttribute(
      'href',
      '#/history/4',
    )
  })

  it('cancelling the confirmation changes nothing', async () => {
    const { calls } = fakeApi({})
    const { user } = renderBar()
    await user.click(screen.getByRole('button', { name: 'Link 3 files' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(calls).toHaveLength(0)
  })

  it('uses the mode in the wording', async () => {
    fakeApi({})
    const { user } = renderBar(samplePlan(), { ...REQUEST, mode: 'rename' })
    await user.click(screen.getByRole('button', { name: 'Move 3 files' }))
    expect(screen.getByRole('alertdialog')).toHaveTextContent('will be moved into the library')
  })

  it('undoes the run it just made, after confirming', async () => {
    const { calls } = fakeApi({
      'POST /apply': { run_id: 4, done: 3, ok: true, error: null },
      'POST /runs/4/undo': { run_id: 4, undone: 3, ok: true, problems: [] },
    })
    const { user, onChanged } = renderBar()
    await user.click(screen.getByRole('button', { name: 'Link 3 files' }))
    await user.click(inDialog('Link 3 files'))
    await user.click(await screen.findByRole('button', { name: 'Undo' }))
    expect(screen.getByRole('alertdialog', { name: 'Undo run 4?' })).toBeInTheDocument()
    await user.click(inDialog('Undo'))
    expect(await screen.findByText(/Undid run 4: 3 files reverted./)).toBeInTheDocument()
    expect(calls.map((c) => c.url)).toEqual(['/apply', '/runs/4/undo'])
    expect(onChanged).toHaveBeenCalledTimes(2)
  })

  it.each([
    ['link', 'rename', 'Link 3 files', '3 files linked', 'Your originals are not touched'],
    ['rename', 'link', 'Move 3 files', '3 files moved', 'moved back to where they were'],
  ] as const)(
    'keeps describing a %s run after the form switches to %s',
    async (applied, switchedTo, button, banner, undoText) => {
      fakeApi({ 'POST /apply': { run_id: 4, done: 3, ok: true, error: null } })
      const onChanged = vi.fn()
      const user = userEvent.setup()
      const { rerender } = render(
        <ActionBar
          request={{ ...REQUEST, mode: applied }}
          plan={samplePlan()}
          loading={false}
          onChanged={onChanged}
        />,
      )
      await user.click(screen.getByRole('button', { name: button }))
      await user.click(inDialog(button))
      expect(await screen.findByText(`Run 4: ${banner}.`)).toBeInTheDocument()

      // The Mode control stays usable after an apply.
      rerender(
        <ActionBar
          request={{ ...REQUEST, mode: switchedTo }}
          plan={samplePlan()}
          loading={false}
          onChanged={onChanged}
        />,
      )
      expect(screen.getByText(`Run 4: ${banner}.`)).toBeInTheDocument()
      await user.click(screen.getByRole('button', { name: 'Undo' }))
      expect(screen.getByRole('alertdialog')).toHaveTextContent(undoText)
    },
  )

  it('applies exactly what the dialog showed, and refuses if the inputs changed', async () => {
    const { calls } = fakeApi({ 'POST /apply': { run_id: 4, done: 3, ok: true, error: null } })
    const onChanged = vi.fn()
    const user = userEvent.setup()
    const bar = (request: ApplyRequest, loading = false) => (
      <ActionBar request={request} plan={samplePlan()} loading={loading} onChanged={onChanged} />
    )
    const { rerender } = render(bar(REQUEST))
    await user.click(screen.getByRole('button', { name: 'Link 3 files' }))

    // The source changes while the dialog is open: the preview reloads.
    const edited = { ...REQUEST, source: 'D:\\Elsewhere' }
    rerender(bar(edited, true))
    expect(inDialog('Link 3 files')).toBeDisabled()
    expect(screen.getByRole('alertdialog')).toHaveTextContent('The folders or pattern changed')
    rerender(bar(edited))
    expect(inDialog('Link 3 files')).toBeDisabled()

    // Back to what was previewed (a new but equal object): confirming works and sends it.
    rerender(bar({ ...REQUEST }))
    await user.click(inDialog('Link 3 files'))
    expect(await screen.findByText('Run 4: 3 files linked.')).toBeInTheDocument()
    expect(calls).toEqual([{ method: 'POST', url: '/apply', body: REQUEST }])
  })

  it('reports kept files after undo', async () => {
    fakeApi({
      'POST /apply': { run_id: 4, done: 3, ok: true, error: null },
      'POST /runs/4/undo': { run_id: 4, undone: 2, ok: false, problems: ['x: kept'] },
    })
    const { user } = renderBar()
    await user.click(screen.getByRole('button', { name: 'Link 3 files' }))
    await user.click(inDialog('Link 3 files'))
    await user.click(await screen.findByRole('button', { name: 'Undo' }))
    await user.click(inDialog('Undo'))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Undid 2 files from run 4, but kept 1 file for safety.',
    )
    expect(screen.getByRole('link', { name: 'See why in History' })).toHaveAttribute(
      'href',
      '#/history/4',
    )
  })

  it('shows a run that stopped partway and offers to undo it', async () => {
    fakeApi({
      'POST /apply': { run_id: 5, done: 1, ok: false, error: 'Access is denied: D:\\x.mkv' },
    })
    const { user } = renderBar()
    await user.click(screen.getByRole('button', { name: 'Link 3 files' }))
    await user.click(inDialog('Link 3 files'))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Run 5 stopped after 1 file: Access is denied',
    )
    expect(screen.getByRole('button', { name: 'Undo what was done' })).toBeInTheDocument()
  })

  it('shows API errors', async () => {
    fakeApi({ 'POST /apply': () => errorResponse(409, { message: 'The plan has 1 conflict(s)' }) })
    const { user } = renderBar()
    await user.click(screen.getByRole('button', { name: 'Link 3 files' }))
    await user.click(inDialog('Link 3 files'))
    expect(await screen.findByRole('alert')).toHaveTextContent('The plan has 1 conflict(s)')
  })

  it('is disabled with a reason when there are conflicts', () => {
    fakeApi({})
    const plan = samplePlan({
      ok: false,
      conflicts: [
        {
          target: 'D:\\Media\\TV\\Lost\\Season 01\\Lost - s01e01.mkv',
          sources: ['a', 'b'],
          reason: 'Several files would get the same name.',
        },
      ],
    })
    renderBar(plan)
    expect(screen.getByRole('button', { name: 'Link 3 files' })).toBeDisabled()
    expect(screen.getByText(/1 conflict: Several files would get the same name/)).toHaveClass(
      'bad-banner',
    )
  })

  it('is disabled when input is incomplete', () => {
    fakeApi({})
    renderBar(null, null)
    expect(screen.getByRole('button', { name: 'Link 0 files' })).toBeDisabled()
  })
})

describe('blockedReason', () => {
  it('explains why nothing can be applied', () => {
    expect(blockedReason(null, false)).toBeNull()
    expect(blockedReason(null, true)?.text).toBe('Waiting for the preview…')
    expect(blockedReason(samplePlan(), false)).toBeNull()
    expect(blockedReason(samplePlan({ operations: [] }), false)).toEqual({
      text: 'Nothing to change.',
      tone: 'muted',
    })
    expect(blockedReason(samplePlan({ operations: [], skipped: ['x'] }), false)?.text).toBe(
      'Everything is already in place.',
    )
  })

  it('summarizes several conflicts', () => {
    const conflict = { target: 'D:\\Media\\TV\\a.mkv', sources: [], reason: 'Taken.' }
    const plan = samplePlan({ conflicts: [conflict, conflict, conflict] })
    expect(blockedReason(plan, false)).toEqual({
      text: '3 conflicts: Taken (a.mkv) (and 2 more). Fix them and the preview refreshes.',
      tone: 'bad',
    })
  })

  it('pluralizes files', () => {
    expect([files(0), files(1), files(2)]).toEqual(['0 files', '1 file', '2 files'])
  })
})
