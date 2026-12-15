import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { FolderListing } from '../api'
import { errorResponse, fakeApi, type FakeCall } from '../test/fakeApi'
import { FolderPicker } from './FolderPicker'

afterEach(() => vi.unstubAllGlobals())

const HOME = 'C:\\Users\\me'
const LISTINGS: Record<string, FolderListing> = {
  top: {
    path: null,
    parent: null,
    home: HOME,
    folders: [
      { name: 'C:', path: 'C:\\' },
      { name: 'D:', path: 'D:\\' },
    ],
  },
  'D:\\': {
    path: 'D:\\',
    parent: null,
    home: HOME,
    folders: [{ name: 'Media', path: 'D:\\Media' }],
  },
  'D:\\Media': {
    path: 'D:\\Media',
    parent: 'D:\\',
    home: HOME,
    folders: [
      { name: 'Movies', path: 'D:\\Media\\Movies' },
      { name: 'TV', path: 'D:\\Media\\TV' },
    ],
  },
  'D:\\Media\\TV': { path: 'D:\\Media\\TV', parent: 'D:\\Media', home: HOME, folders: [] },
  '~': { path: HOME, parent: 'C:\\Users', home: HOME, folders: [] },
  [HOME]: { path: HOME, parent: 'C:\\Users', home: HOME, folders: [] },
}

function serveFolders() {
  return fakeApi({
    'GET /fs/list': (call: FakeCall) => {
      const path = new URL(call.url, 'http://x').searchParams.get('path')
      const listing = LISTINGS[path ?? 'top']
      return listing ?? errorResponse(404, `Folder doesn't exist: ${path}`)
    },
  })
}

function renderPicker(initialPath: string) {
  const onSelect = vi.fn()
  const onClose = vi.fn()
  render(
    <FolderPicker title="Pick" initialPath={initialPath} onSelect={onSelect} onClose={onClose} />,
  )
  return { onSelect, onClose, user: userEvent.setup() }
}

describe('FolderPicker', () => {
  it('opens at the current folder, navigates in, and selects', async () => {
    serveFolders()
    const { onSelect, user } = renderPicker('D:\\Media')
    await user.click(await screen.findByRole('button', { name: /TV/ }))
    expect(await screen.findByText('No folders here.')).toBeInTheDocument()
    expect(screen.getByText('D:\\Media\\TV')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Select this folder' }))
    expect(onSelect).toHaveBeenCalledWith('D:\\Media\\TV')
  })

  it('goes up, and from a drive root up to the drive list', async () => {
    serveFolders()
    const { user } = renderPicker('D:\\Media')
    await screen.findByRole('button', { name: /Movies/ })
    await user.click(screen.getByRole('button', { name: 'Up' }))
    expect(await screen.findByRole('button', { name: /Media/ })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Up' }))
    expect(await screen.findByRole('button', { name: /D:/ })).toBeInTheDocument()
    expect(screen.getByText('Computer', { selector: '.picker-path' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Up' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Select this folder' })).toBeDisabled()
  })

  it('falls back to home when the starting folder is gone', async () => {
    const { calls } = serveFolders()
    renderPicker('Z:\\gone')
    expect(await screen.findByText(HOME, { selector: '.picker-path' })).toBeInTheDocument()
    expect(calls.map((c) => c.url)).toEqual(['/fs/list?path=Z%3A%5Cgone', '/fs/list?path=~'])
  })

  it('shows errors from navigation without closing', async () => {
    fakeApi({
      'GET /fs/list': (call: FakeCall) =>
        call.url.includes('Locked')
          ? errorResponse(403, "Can't open D:\\Locked: permission denied")
          : {
              path: 'D:\\',
              parent: null,
              home: HOME,
              folders: [{ name: 'Locked', path: 'D:\\Locked' }],
            },
    })
    const { user, onClose } = renderPicker('D:\\')
    await user.click(await screen.findByRole('button', { name: /Locked/ }))
    expect(await screen.findByText(/permission denied/)).toBeInTheDocument()
    expect(onClose).not.toHaveBeenCalled()
  })

  it('Home and Computer shortcuts', async () => {
    const { calls } = serveFolders()
    const { user } = renderPicker('D:\\Media')
    await screen.findByRole('button', { name: /Movies/ })
    await user.click(screen.getByRole('button', { name: 'Home' }))
    await waitFor(() => expect(calls.at(-1)?.url).toBe(`/fs/list?path=${encodeURIComponent(HOME)}`))
    await user.click(screen.getByRole('button', { name: 'Computer' }))
    await waitFor(() => expect(calls.at(-1)?.url).toBe('/fs/list'))
  })

  it('closes on Escape and Cancel', async () => {
    serveFolders()
    const { user, onClose } = renderPicker('D:\\Media')
    await screen.findByRole('button', { name: /Movies/ })
    await user.keyboard('{Escape}')
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(onClose).toHaveBeenCalledTimes(2)
  })
})
