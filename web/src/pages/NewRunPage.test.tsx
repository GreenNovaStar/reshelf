import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { errorResponse, fakeApi } from '../test/fakeApi'
import { samplePlan } from '../test/plans'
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

describe('New run: live preview', () => {
  it('previews once typing pauses and renders the result', async () => {
    localStorage.setItem(
      SETTINGS_KEY,
      JSON.stringify({ source: 'D:\\Downloads\\TV', dest: 'D:\\Media\\TV', preset: 'kodi' }),
    )
    const { calls } = fakeApi({
      'GET /presets': PRESETS,
      'POST /preview': samplePlan(),
    })
    const user = userEvent.setup()
    render(<NewRunPage />)
    expect(screen.getByRole('status')).toHaveTextContent('Type a pattern to see a preview.')

    await user.type(screen.getByLabelText('Pattern'), '{{show}.S{{season}E{{episode}*')
    expect(await screen.findByText(/Matches/)).toHaveTextContent('Matches 2 of 3 videos')

    const previews = calls.filter((c) => c.url === '/preview')
    expect(previews).toHaveLength(1)
    expect(previews[0].body).toEqual({
      source: 'D:\\Downloads\\TV',
      dest: 'D:\\Media\\TV',
      pattern: '{show}.S{season}E{episode}*',
      regex: false,
      preset: 'kodi',
    })
    expect(screen.getAllByRole('row')).toHaveLength(4)
  })

  it('shows API errors in the status line', async () => {
    localStorage.setItem(
      SETTINGS_KEY,
      JSON.stringify({ source: 'D:\\x', dest: 'D:\\y', pattern: '{nope}' }),
    )
    fakeApi({
      'GET /presets': PRESETS,
      'POST /preview': () => errorResponse(400, 'Unknown field(s): nope.'),
    })
    render(<NewRunPage />)
    expect(await screen.findByText('✗ Unknown field(s): nope.')).toBeInTheDocument()
  })
})
