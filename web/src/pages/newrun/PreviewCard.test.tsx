import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { PlannedOperation } from '../../api'
import { samplePlan } from '../../test/plans'
import { PreviewCard, ROW_LIMIT } from './PreviewCard'

describe('PreviewCard', () => {
  it('shows a placeholder until there is a plan', () => {
    render(<PreviewCard plan={null} placeholder="Type a pattern to see a preview." />)
    expect(screen.getByText('Type a pattern to see a preview.')).toBeInTheDocument()
  })

  it('counts each tab', () => {
    render(<PreviewCard plan={samplePlan()} placeholder="" />)
    expect(screen.getByRole('tab', { name: 'Changes3' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Unmatched1' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Conflicts0' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Already in place0' })).toBeInTheDocument()
  })

  it('highlights captured fields and nests companions under their video', () => {
    const { container } = render(<PreviewCard plan={samplePlan()} placeholder="" />)
    const highlighted = [...container.querySelectorAll('.hl')].map((el) => [
      el.textContent,
      el.getAttribute('title'),
    ])
    expect(highlighted.slice(0, 3)).toEqual([
      ['The.Office', 'show'],
      ['02', 'season'],
      ['05', 'episode'],
    ])
    const rows = screen.getAllByRole('row').slice(1)
    expect(rows.map((r) => r.textContent)).toEqual([
      'The.Office.S02E05.720p.mkv→The Office/Season 02/The Office - s02e05.mkv',
      'The.Office.S02E05.720p.en.srtsubtitle→The Office/Season 02/The Office - s02e05.en.srt',
      'sub/The.Office.S02E06.mkv→The Office/Season 02/The Office - s02e06.mkv',
    ])
    expect(rows[1]).toHaveClass('comp')
  })

  it('shows the library as a folder tree', async () => {
    render(<PreviewCard plan={samplePlan()} placeholder="" />)
    await userEvent.click(screen.getByRole('radio', { name: 'Folder tree' }))
    expect(screen.getByText('The Office/')).toBeInTheDocument()
    expect(screen.getByText('Season 02/')).toBeInTheDocument()
    expect(screen.getByText('The Office - s02e06.mkv')).toBeInTheDocument()
  })

  it('lists unmatched files with the text the pattern saw', async () => {
    render(<PreviewCard plan={samplePlan()} placeholder="" />)
    await userEvent.click(screen.getByRole('tab', { name: /Unmatched/ }))
    const panel = screen.getByRole('tabpanel')
    expect(within(panel).getByText('holiday')).toBeInTheDocument()
    expect(within(panel).getByText('holiday.mp4')).toBeInTheDocument()
  })

  it('explains conflicts', async () => {
    const plan = samplePlan({
      ok: false,
      conflicts: [
        {
          target: 'D:\\Media\\TV\\The Office\\Season 02\\The Office - s02e05.mkv',
          sources: ['D:\\Downloads\\TV\\a\\x.mkv', 'D:\\Downloads\\TV\\b\\x.mkv'],
          reason: 'Several files would get the same name.',
        },
      ],
    })
    render(<PreviewCard plan={plan} placeholder="" />)
    const tab = screen.getByRole('tab', { name: /Conflicts/ })
    expect(tab).toHaveClass('bad-tab')
    await userEvent.click(tab)
    expect(screen.getByText('Several files would get the same name.')).toBeInTheDocument()
    expect(screen.getByText('← a/x.mkv')).toBeInTheDocument()
    expect(screen.getByText('← b/x.mkv')).toBeInTheDocument()
  })

  it('shows warnings', () => {
    render(
      <PreviewCard plan={samplePlan({ warnings: ['Path is 270 characters'] })} placeholder="" />,
    )
    expect(screen.getByText('Path is 270 characters')).toBeInTheDocument()
  })

  it('limits very long lists', () => {
    const operations: PlannedOperation[] = Array.from({ length: ROW_LIMIT + 5 }, (_, i) => ({
      source: `D:\\Downloads\\TV\\f${i}.mkv`,
      target: `D:\\Media\\TV\\f${i}.mkv`,
      companion_of: null,
      match: null,
    }))
    render(<PreviewCard plan={samplePlan({ operations })} placeholder="" />)
    expect(screen.getAllByRole('row')).toHaveLength(ROW_LIMIT + 1)
    expect(
      screen.getByText(`Showing the first ${ROW_LIMIT} of ${ROW_LIMIT + 5}.`),
    ).toBeInTheDocument()
  })

  it('highlights path patterns across folders', () => {
    const plan = samplePlan({
      operations: [
        {
          source: 'D:\\Downloads\\TV\\Severance\\Season 2\\sev.e03.mkv',
          target: 'D:\\Media\\TV\\Severance\\Season 02\\Severance - s02e03.mkv',
          companion_of: null,
          match: {
            subject: 'Severance/Season 2/sev.e03',
            fields: { show: 'Severance', season: 2, episode: 3 },
            spans: { show: [0, 9], season: [17, 18], episode: [24, 26] },
          },
        },
      ],
    })
    const { container } = render(<PreviewCard plan={plan} placeholder="" />)
    expect([...container.querySelectorAll('.hl')].map((el) => el.textContent)).toEqual([
      'Severance',
      '2',
      '03',
    ])
    expect(screen.getAllByRole('row')[1]).toHaveTextContent('Severance/Season 2/sev.e03.mkv')
  })
})
