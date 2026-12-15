import { useState } from 'react'
import type { Plan, PlannedOperation } from '../../api'
import {
  buildTree,
  fieldClass,
  groupOperations,
  highlightSegments,
  relativePath,
  splitName,
  type TreeNode,
} from './display'

type Tab = 'changes' | 'unmatched' | 'conflicts' | 'skipped'
type View = 'list' | 'tree'

/** Rows rendered per tab; huge libraries would otherwise make the page sluggish. */
export const ROW_LIMIT = 500

interface Props {
  plan: Plan | null
  /** Shown instead of rows when there's no plan yet. */
  placeholder: string
}

export function PreviewCard({ plan, placeholder }: Props) {
  const [tab, setTab] = useState<Tab>('changes')
  const [view, setView] = useState<View>('list')

  const tabs: { id: Tab; label: string; count: number; tone?: string }[] = [
    { id: 'changes', label: 'Changes', count: plan?.operations.length ?? 0 },
    { id: 'unmatched', label: 'Unmatched', count: plan?.unmatched.length ?? 0, tone: 'warn-tab' },
    { id: 'conflicts', label: 'Conflicts', count: plan?.conflicts.length ?? 0, tone: 'bad-tab' },
    { id: 'skipped', label: 'Already in place', count: plan?.skipped.length ?? 0 },
  ]

  return (
    <section className="card preview" aria-label="Preview">
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            className={`tab${tab === t.id ? ' on' : ''}${t.count && t.tone ? ` ${t.tone}` : ''}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
            <span className="n">{t.count}</span>
          </button>
        ))}
        {tab === 'changes' && (
          <div className="seg tabs-right" role="radiogroup" aria-label="View">
            {(['list', 'tree'] as const).map((v) => (
              <button
                key={v}
                type="button"
                role="radio"
                aria-checked={view === v}
                className={view === v ? 'on' : undefined}
                onClick={() => setView(v)}
              >
                {v === 'list' ? 'List' : 'Folder tree'}
              </button>
            ))}
          </div>
        )}
      </div>
      {plan && plan.warnings.length > 0 && (
        <ul className="warnings">
          {plan.warnings.map((w) => (
            <li key={w} className="warn">
              {w}
            </li>
          ))}
        </ul>
      )}
      <div className="preview-body" role="tabpanel">
        {!plan ? (
          <div className="empty">{placeholder}</div>
        ) : tab === 'changes' ? (
          view === 'list' ? (
            <ChangesList plan={plan} />
          ) : (
            <ChangesTree plan={plan} />
          )
        ) : tab === 'unmatched' ? (
          <Unmatched plan={plan} />
        ) : tab === 'conflicts' ? (
          <Conflicts plan={plan} />
        ) : (
          <Skipped plan={plan} />
        )}
      </div>
    </section>
  )
}

function ChangesList({ plan }: { plan: Plan }) {
  if (plan.operations.length === 0) {
    return <div className="empty">Nothing to change.</div>
  }
  const groups = groupOperations(plan.operations)
  const rows: { op: PlannedOperation; companion: boolean }[] = groups.flatMap((g) => [
    { op: g.video, companion: false },
    ...g.companions.map((op) => ({ op, companion: true })),
  ])
  return (
    <>
      <table className="mono preview-table">
        <thead>
          <tr>
            <th>Current name</th>
            <th aria-hidden="true" />
            <th>New name in library</th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, ROW_LIMIT).map(({ op, companion }) => (
            <tr key={op.source} className={companion ? 'comp' : undefined}>
              <td>
                <SourceName op={op} root={plan.source_root} />
                {companion && <span className="tag">{companionKind(op.source)}</span>}
              </td>
              <td className="arrow" aria-label="becomes">
                →
              </td>
              <td>
                <TargetName path={relativePath(op.target, plan.dest_root)} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <MoreRows total={rows.length} />
    </>
  )
}

/** The current file name, with the parts the pattern captured highlighted. */
export function SourceName({ op, root }: { op: PlannedOperation; root: string }) {
  const relative = relativePath(op.source, root)
  const { dir, ext } = splitName(relative)
  if (!op.match) return <>{relative}</>
  // Patterns with "/" see the relative path (without extension), which already
  // includes the folders; other patterns see just the stem.
  const prefix = op.match.subject.includes('/') ? '' : dir
  return (
    <>
      {prefix && <span className="dir">{prefix}</span>}
      {highlightSegments(op.match.subject, op.match.spans).map((seg, i) =>
        seg.field ? (
          <span key={i} className={`hl ${fieldClass(seg.field)}`} title={seg.field}>
            {seg.text}
          </span>
        ) : (
          <span key={i}>{seg.text}</span>
        ),
      )}
      {ext}
    </>
  )
}

function TargetName({ path }: { path: string }) {
  const slash = path.lastIndexOf('/')
  return (
    <>
      <span className="dir">{path.slice(0, slash + 1)}</span>
      <span className="strong">{path.slice(slash + 1)}</span>
    </>
  )
}

function companionKind(path: string): string {
  return path.toLowerCase().endsWith('.nfo') ? 'info' : 'subtitle'
}

function ChangesTree({ plan }: { plan: Plan }) {
  if (plan.operations.length === 0) return <div className="empty">Nothing to change.</div>
  const tree = buildTree(plan.operations.map((op) => relativePath(op.target, plan.dest_root)))
  return (
    <div className="tree mono">
      <div className="tree-root">{plan.dest_root}</div>
      <TreeLevel nodes={tree} />
    </div>
  )
}

function TreeLevel({ nodes }: { nodes: TreeNode[] }) {
  return (
    <ul>
      {nodes.map((node) => (
        <li key={node.name}>
          {node.children.length > 0 ? (
            <>
              <span className="tree-folder">{node.name}/</span>{' '}
              <span className="muted">({node.files})</span>
              <TreeLevel nodes={node.children} />
            </>
          ) : (
            node.name
          )}
        </li>
      ))}
    </ul>
  )
}

function Unmatched({ plan }: { plan: Plan }) {
  if (plan.unmatched.length === 0) {
    return <div className="empty">Every video matched the pattern.</div>
  }
  return (
    <>
      <p className="tab-note">
        These videos didn&apos;t match the pattern and will be left alone. The pattern was compared
        against the text shown.
      </p>
      <table className="mono preview-table">
        <tbody>
          {plan.unmatched.slice(0, ROW_LIMIT).map((file) => (
            <tr key={file.path}>
              <td>{file.subject}</td>
              <td className="dir">{relativePath(file.path, plan.source_root)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <MoreRows total={plan.unmatched.length} />
    </>
  )
}

function Conflicts({ plan }: { plan: Plan }) {
  if (plan.conflicts.length === 0) return <div className="empty">No conflicts.</div>
  return (
    <ul className="conflicts">
      {plan.conflicts.map((c) => (
        <li key={c.target}>
          <div className="mono">
            <span className="bad">{relativePath(c.target, plan.dest_root)}</span>
          </div>
          <div>{c.reason}</div>
          <ul className="mono">
            {c.sources.map((s) => (
              <li key={s} className="dir">
                ← {relativePath(s, plan.source_root)}
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  )
}

function Skipped({ plan }: { plan: Plan }) {
  if (plan.skipped.length === 0) return <div className="empty">Nothing is in place yet.</div>
  return (
    <>
      <p className="tab-note">These are already at their target and will be left alone.</p>
      <ul className="mono plain-list">
        {plan.skipped.slice(0, ROW_LIMIT).map((path) => (
          <li key={path}>{relativePath(path, plan.source_root)}</li>
        ))}
      </ul>
      <MoreRows total={plan.skipped.length} />
    </>
  )
}

function MoreRows({ total }: { total: number }) {
  if (total <= ROW_LIMIT) return null
  return (
    <div className="more-rows">
      Showing the first {ROW_LIMIT} of {total}.
    </div>
  )
}
