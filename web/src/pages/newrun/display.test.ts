import { describe, expect, it } from 'vitest'
import type { PlannedOperation } from '../../api'
import {
  buildTree,
  fieldClass,
  groupOperations,
  highlightSegments,
  relativePath,
  splitName,
  tokenizePattern,
} from './display'

describe('tokenizePattern', () => {
  it('splits templates into fields, wildcards, and literals', () => {
    expect(tokenizePattern('{show}.S{season}E{episode}*', false)).toEqual([
      { text: '{show}', kind: 'show' },
      { text: '.S', kind: null },
      { text: '{season}', kind: 'season' },
      { text: 'E', kind: null },
      { text: '{episode}', kind: 'episode' },
      { text: '*', kind: '*' },
    ])
  })

  it('marks regex named groups only', () => {
    expect(tokenizePattern('(?P<show>.+?)\\.(\\d+)*', true)).toEqual([
      { text: '(?P<show>', kind: 'show' },
      { text: '.+?)\\.(\\d+)*', kind: null },
    ])
  })

  it('handles empty and plain patterns', () => {
    expect(tokenizePattern('', false)).toEqual([])
    expect(tokenizePattern('abc', false)).toEqual([{ text: 'abc', kind: null }])
  })
})

describe('highlightSegments', () => {
  it('cuts the subject at the spans', () => {
    const spans = { episode: [15, 17], show: [0, 10], season: [12, 14] } as Record<
      string,
      [number, number]
    >
    expect(highlightSegments('The.Office.S02E05.720p', spans)).toEqual([
      { text: 'The.Office', field: 'show' },
      { text: '.S', field: null },
      { text: '02', field: 'season' },
      { text: 'E', field: null },
      { text: '05', field: 'episode' },
      { text: '.720p', field: null },
    ])
  })

  it('skips overlapping and empty spans', () => {
    expect(highlightSegments('abcdef', { show: [0, 4], title: [2, 5], year: [5, 5] })).toEqual([
      { text: 'abcd', field: 'show' },
      { text: 'ef', field: null },
    ])
  })
})

describe('paths', () => {
  it('makes paths relative to a root, ignoring case and separator style', () => {
    expect(relativePath('D:\\Downloads\\TV\\a\\b.mkv', 'd:\\downloads\\tv')).toBe('a/b.mkv')
    expect(relativePath('/media/tv/x.mkv', '/media/tv/')).toBe('x.mkv')
    expect(relativePath('E:\\other\\x.mkv', 'D:\\Downloads')).toBe('E:/other/x.mkv')
  })

  it('splits folder, stem, and extension', () => {
    expect(splitName('Show/Season 01/Show - s01e01.en.srt')).toEqual({
      dir: 'Show/Season 01/',
      stem: 'Show - s01e01.en',
      ext: '.srt',
    })
    expect(splitName('noext')).toEqual({ dir: '', stem: 'noext', ext: '' })
    expect(splitName('.hidden')).toEqual({ dir: '', stem: '.hidden', ext: '' })
  })
})

describe('groupOperations', () => {
  const op = (source: string, companion_of: string | null = null): PlannedOperation => ({
    source,
    target: `t/${source}`,
    companion_of,
    match: null,
  })

  it('puts companions under their video', () => {
    const groups = groupOperations([
      op('a.mkv'),
      op('b.mkv'),
      op('a.srt', 'a.mkv'),
      op('x.srt', 'gone.mkv'),
    ])
    expect(groups.map((g) => [g.video.source, g.companions.map((c) => c.source)])).toEqual([
      ['a.mkv', ['a.srt']],
      ['b.mkv', []],
      ['x.srt', []],
    ])
  })
})

describe('buildTree', () => {
  it('nests paths, counts files, and sorts folders first then numerically', () => {
    const tree = buildTree([
      'Lost/Season 10/e1.mkv',
      'Lost/Season 2/e1.mkv',
      'Lost/Season 2/e2.mkv',
      'Heat/Heat.mkv',
      'readme.txt',
    ])
    expect(tree.map((n) => [n.name, n.files])).toEqual([
      ['Heat', 1],
      ['Lost', 3],
      ['readme.txt', 1],
    ])
    expect(tree[1].children.map((n) => n.name)).toEqual(['Season 2', 'Season 10'])
  })
})

describe('fieldClass', () => {
  it('shares colors between related fields', () => {
    expect(fieldClass('episode_end')).toBe(fieldClass('episode'))
    expect(fieldClass('episode_title')).toBe(fieldClass('title'))
    expect(fieldClass('bogus')).toBe('f-unknown')
  })
})
