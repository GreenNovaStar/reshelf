import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import type { Plan } from '../../api'
import { samplePlan } from '../../test/plans'
import { PatternCard } from './PatternCard'

function Harness(props: {
  initial?: string
  regex?: boolean
  plan?: Plan | null
  error?: string | null
  waitingFor?: string | null
  onChange?: (u: { pattern?: string; regex?: boolean }) => void
}) {
  const [pattern, setPattern] = useState(props.initial ?? '')
  const [regex, setRegex] = useState(props.regex ?? false)
  return (
    <PatternCard
      pattern={pattern}
      regex={regex}
      plan={props.plan ?? null}
      error={props.error ?? null}
      loading={false}
      waitingFor={props.waitingFor ?? null}
      onChange={(u) => {
        if (u.pattern !== undefined) setPattern(u.pattern)
        if (u.regex !== undefined) setRegex(u.regex)
        props.onChange?.(u)
      }}
    />
  )
}

describe('PatternCard', () => {
  it('colors fields as you type', async () => {
    const { container } = render(<Harness />)
    await userEvent.type(screen.getByLabelText('Pattern'), '{{show}.S{{season}*{{bogus}')
    const colored = [...container.querySelectorAll('.pattern-backdrop span')].map((el) => [
      el.textContent,
      el.className,
    ])
    expect(colored).toEqual([
      ['{show}', 'f-show'],
      ['.S', ''],
      ['{season}', 'f-season'],
      ['*', 'f-wild'],
      ['{bogus}', 'f-unknown'],
    ])
  })

  it('inserts fields at the cursor', async () => {
    render(<Harness initial="{show}.S" />)
    const input = screen.getByLabelText('Pattern') as HTMLInputElement
    await userEvent.click(input)
    input.setSelectionRange(6, 6)
    await userEvent.click(screen.getByRole('button', { name: '* anything' }))
    expect(input).toHaveValue('{show}*.S')
    input.setSelectionRange(input.value.length, input.value.length)
    await userEvent.click(screen.getByRole('button', { name: '{season}' }))
    expect(input).toHaveValue('{show}*.S{season}')
  })

  it('switches to regex, where chips insert named groups', async () => {
    render(<Harness />)
    await userEvent.click(screen.getByRole('radio', { name: 'Regex' }))
    expect(screen.queryByRole('button', { name: '* anything' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '{show}' }))
    await userEvent.click(screen.getByRole('button', { name: '{episode}' }))
    expect(screen.getByLabelText('Pattern')).toHaveValue('(?P<show>.+?)(?P<episode>\\d+)')
  })

  it('reports the pattern kind and how many videos matched', () => {
    render(<Harness initial="{show}.S{season}E{episode}*" plan={samplePlan()} />)
    expect(screen.getByRole('status')).toHaveTextContent('✓ Episode patternMatches 2 of 3 videos')
  })

  it('shows pattern errors', () => {
    render(<Harness initial="{nope}" error="Unknown field(s): nope." />)
    expect(screen.getByRole('status')).toHaveTextContent('✗ Unknown field(s): nope.')
  })

  it('says what is missing before a preview is possible', () => {
    render(<Harness waitingFor="Type a pattern to see a preview." />)
    expect(screen.getByRole('status')).toHaveTextContent('Type a pattern to see a preview.')
  })

  it('opens and closes pattern help', async () => {
    const onChange = vi.fn()
    render(<Harness onChange={onChange} />)
    await userEvent.click(screen.getByRole('button', { name: '? Pattern help' }))
    expect(screen.getByRole('region', { name: 'Pattern help' })).toHaveTextContent(
      '[Group] Frieren - 07 [1080p].mkv',
    )
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('region', { name: 'Pattern help' })).not.toBeInTheDocument()
    expect(onChange).not.toHaveBeenCalled()
  })
})
