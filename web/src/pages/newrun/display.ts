import type { Match, PlannedOperation } from '../../api'

/** Pattern fields, in the order the chips show them. */
export const FIELDS = [
  'show',
  'season',
  'episode',
  'episode_end',
  'episode_title',
  'title',
  'year',
] as const

export type FieldName = (typeof FIELDS)[number]

/** CSS color class for a field; related fields share a color. */
export function fieldClass(field: string): string {
  switch (field) {
    case 'show':
      return 'f-show'
    case 'season':
      return 'f-season'
    case 'episode':
    case 'episode_end':
      return 'f-episode'
    case 'title':
    case 'episode_title':
      return 'f-title'
    case 'year':
      return 'f-year'
    default:
      return 'f-unknown'
  }
}

export interface Token {
  text: string
  /** A field name, "*" for a wildcard, or null for literal text. */
  kind: string | null
}

/** Split a pattern into colorable tokens. Templates use {field} and *; regexes use (?P<field>. */
export function tokenizePattern(pattern: string, regex: boolean): Token[] {
  const tokenRe = regex ? /\(\?P<(\w+)>/g : /\{(\w+)\}|\*/g
  const tokens: Token[] = []
  let last = 0
  for (const m of pattern.matchAll(tokenRe)) {
    if (m.index > last) tokens.push({ text: pattern.slice(last, m.index), kind: null })
    tokens.push({ text: m[0], kind: m[1] ?? '*' })
    last = m.index + m[0].length
  }
  if (last < pattern.length) tokens.push({ text: pattern.slice(last), kind: null })
  return tokens
}

export interface Segment {
  text: string
  field: string | null
}

/** Cut `subject` into plain and field-highlighted pieces using the match spans. */
export function highlightSegments(subject: string, spans: Match['spans']): Segment[] {
  const ordered = Object.entries(spans)
    .filter(([, [start, end]]) => end > start)
    .sort((a, b) => a[1][0] - b[1][0])
  const segments: Segment[] = []
  let pos = 0
  for (const [field, [start, end]] of ordered) {
    if (start < pos) continue // overlapping groups (possible in regexes): keep the first
    if (start > pos) segments.push({ text: subject.slice(pos, start), field: null })
    segments.push({ text: subject.slice(start, end), field })
    pos = end
  }
  if (pos < subject.length) segments.push({ text: subject.slice(pos), field: null })
  return segments
}

/** `path` relative to `root`, with "/" separators. Falls back to the full path. */
export function relativePath(path: string, root: string): string {
  const norm = (p: string) => p.replaceAll('\\', '/')
  const p = norm(path)
  const r = norm(root).replace(/\/+$/, '')
  return p.toLowerCase().startsWith(r.toLowerCase() + '/') ? p.slice(r.length + 1) : p
}

/** Split "a/b/name.ext" into its folder ("a/b/"), stem ("name"), and extension (".ext"). */
export function splitName(relative: string): { dir: string; stem: string; ext: string } {
  const slash = relative.lastIndexOf('/')
  const dir = relative.slice(0, slash + 1)
  const name = relative.slice(slash + 1)
  const dot = name.lastIndexOf('.')
  return dot > 0
    ? { dir, stem: name.slice(0, dot), ext: name.slice(dot) }
    : { dir, stem: name, ext: '' }
}

export interface OperationGroup {
  video: PlannedOperation
  companions: PlannedOperation[]
}

/** Videos with their subtitles/.nfo files, in the plan's order. */
export function groupOperations(operations: PlannedOperation[]): OperationGroup[] {
  const groups = new Map<string, OperationGroup>()
  const orphans: PlannedOperation[] = []
  for (const op of operations) {
    if (op.companion_of === null) groups.set(op.source, { video: op, companions: [] })
  }
  for (const op of operations) {
    if (op.companion_of === null) continue
    const group = groups.get(op.companion_of)
    if (group) group.companions.push(op)
    else orphans.push(op)
  }
  return [...groups.values(), ...orphans.map((op) => ({ video: op, companions: [] }))]
}

export interface TreeNode {
  name: string
  children: TreeNode[]
  /** Number of files at or below this node. */
  files: number
}

/** Build a folder tree from "/"-separated relative paths. Folders sort before files. */
export function buildTree(paths: string[]): TreeNode[] {
  const root: TreeNode = { name: '', children: [], files: 0 }
  for (const path of paths) {
    let node = root
    node.files += 1
    for (const part of path.split('/')) {
      let child = node.children.find((c) => c.name === part)
      if (!child) {
        child = { name: part, children: [], files: 0 }
        node.children.push(child)
      }
      child.files += 1
      node = child
    }
  }
  const sort = (nodes: TreeNode[]) => {
    nodes.sort(
      (a, b) =>
        Number(b.children.length > 0) - Number(a.children.length > 0) ||
        a.name.localeCompare(b.name, undefined, { numeric: true }),
    )
    nodes.forEach((n) => sort(n.children))
  }
  sort(root.children)
  return root.children
}
