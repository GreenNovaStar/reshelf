import { afterEach, describe, expect, it } from 'vitest'
import { load } from './storage'

const DEFAULTS = { source: '', count: 1, flag: false }

afterEach(() => localStorage.clear())

describe('load', () => {
  it('returns defaults when nothing is stored', () => {
    expect(load('k', DEFAULTS)).toEqual(DEFAULTS)
  })

  it('takes stored values of the right type and ignores the rest', () => {
    localStorage.setItem(
      'k',
      JSON.stringify({ source: 'C:/x', count: 'two', flag: true, extra: 1 }),
    )
    expect(load('k', DEFAULTS)).toEqual({ source: 'C:/x', count: 1, flag: true })
  })

  it.each(['not json', 'null', '"a string"', '[1,2]'])('survives bad stored data: %s', (raw) => {
    localStorage.setItem('k', raw)
    expect(load('k', DEFAULTS)).toEqual(DEFAULTS)
  })
})
