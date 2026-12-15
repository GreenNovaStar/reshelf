import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { fakeApi } from '../test/fakeApi'
import { NewRunPage } from './NewRunPage'
import { SETTINGS_KEY } from './newrun/settings'

const PRESETS = [
  { name: 'plex', description: 'Plex: Show (Year)/Season 01/Show (Year) - s01e01 - Title.ext' },
  {
    name: 'jellyfin',
    description: 'Jellyfin / Emby: Show (Year)/Season 01/Show (Year) S01E01 - Title.ext',
  },
  { name: 'kodi', description: 'Kodi: Show (Year)/Season 01/Show (Year) S01E01E02 - Title.ext' },
]

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

function setup() {
  fakeApi({
    'GET /presets': PRESETS,
    'GET /fs/list': { path: 'D:\\Media', parent: 'D:\\', home: 'C:\\Users\\me', folders: [] },
  })
  return userEvent.setup()
}

describe('New run: folders and layout', () => {
  it('shows presets from the API with the example layout', async () => {
    const user = setup()
    render(<NewRunPage />)
    const plex = await screen.findByRole('radio', { name: 'Plex' })
    expect(plex).toHaveAttribute('aria-checked', 'true')
    expect(
      screen.getByText('Show (Year)/Season 01/Show (Year) - s01e01 - Title.ext'),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('radio', { name: 'Jellyfin / Emby' }))
    expect(screen.getByRole('radio', { name: 'Jellyfin / Emby' })).toHaveAttribute(
      'aria-checked',
      'true',
    )
    expect(
      screen.getByText('Show (Year)/Season 01/Show (Year) S01E01 - Title.ext'),
    ).toBeInTheDocument()
  })

  it('explains the selected mode', async () => {
    const user = setup()
    render(<NewRunPage />)
    expect(screen.getByText(/Hardlinks: originals stay put/)).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: 'Copy' }))
    expect(screen.getByText(/Full copies: works across drives/)).toBeInTheDocument()
  })

  it('fills a folder from the picker', async () => {
    const user = setup()
    render(<NewRunPage />)
    await user.click(screen.getAllByRole('button', { name: 'Browse…' })[1])
    await user.click(await screen.findByRole('button', { name: 'Select this folder' }))
    expect(screen.getByLabelText('Library (destination)')).toHaveValue('D:\\Media')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('remembers settings between visits', async () => {
    const user = setup()
    const { unmount } = render(<NewRunPage />)
    await user.type(screen.getByLabelText('Your files (source)'), 'D:\\Downloads')
    await user.click(screen.getByRole('radio', { name: 'Rename' }))
    unmount()

    render(<NewRunPage />)
    expect(screen.getByLabelText('Your files (source)')).toHaveValue('D:\\Downloads')
    expect(screen.getByRole('radio', { name: 'Rename' })).toHaveAttribute('aria-checked', 'true')
  })

  it('ignores an invalid remembered mode', () => {
    setup()
    localStorage.setItem(SETTINGS_KEY, JSON.stringify({ mode: 'teleport', source: 'D:\\x' }))
    render(<NewRunPage />)
    expect(screen.getByRole('radio', { name: 'Link' })).toHaveAttribute('aria-checked', 'true')
    expect(screen.getByLabelText('Your files (source)')).toHaveValue('D:\\x')
  })
})
