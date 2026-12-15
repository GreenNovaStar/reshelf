import type { Plan } from '../api'

/** A realistic preview response for tests. */
export function samplePlan(overrides: Partial<Plan> = {}): Plan {
  return {
    source_root: 'D:\\Downloads\\TV',
    dest_root: 'D:\\Media\\TV',
    ok: true,
    kind: 'episode',
    videos_total: 3,
    videos_matched: 2,
    operations: [
      {
        source: 'D:\\Downloads\\TV\\The.Office.S02E05.720p.mkv',
        target: 'D:\\Media\\TV\\The Office\\Season 02\\The Office - s02e05.mkv',
        companion_of: null,
        match: {
          subject: 'The.Office.S02E05.720p',
          fields: { show: 'The Office', season: 2, episode: 5 },
          spans: { show: [0, 10], season: [12, 14], episode: [15, 17] },
        },
      },
      {
        source: 'D:\\Downloads\\TV\\The.Office.S02E05.720p.en.srt',
        target: 'D:\\Media\\TV\\The Office\\Season 02\\The Office - s02e05.en.srt',
        companion_of: 'D:\\Downloads\\TV\\The.Office.S02E05.720p.mkv',
        match: null,
      },
      {
        source: 'D:\\Downloads\\TV\\sub\\The.Office.S02E06.mkv',
        target: 'D:\\Media\\TV\\The Office\\Season 02\\The Office - s02e06.mkv',
        companion_of: null,
        match: {
          subject: 'The.Office.S02E06',
          fields: { show: 'The Office', season: 2, episode: 6 },
          spans: { show: [0, 10], season: [12, 14], episode: [15, 17] },
        },
      },
    ],
    unmatched: [{ path: 'D:\\Downloads\\TV\\holiday.mp4', subject: 'holiday' }],
    skipped: [],
    conflicts: [],
    warnings: [],
    ...overrides,
  }
}
