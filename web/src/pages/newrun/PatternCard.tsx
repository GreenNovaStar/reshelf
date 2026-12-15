import { useRef, useState } from 'react'
import type { Plan } from '../../api'
import { Segmented } from '../../components/Segmented'
import { FIELDS, fieldClass, tokenizePattern } from './display'
import { PatternHelp } from './PatternHelp'

interface Props {
  pattern: string
  regex: boolean
  plan: Plan | null
  error: string | null
  loading: boolean
  /** Why there's no preview yet (e.g. folders missing), shown instead of a status. */
  waitingFor: string | null
  onChange: (update: { pattern?: string; regex?: boolean }) => void
}

export function PatternCard({ pattern, regex, plan, error, loading, waitingFor, onChange }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const backdrop = useRef<HTMLDivElement>(null)
  const [helpOpen, setHelpOpen] = useState(false)

  function insert(text: string) {
    const el = input.current
    const start = el?.selectionStart ?? pattern.length
    const end = el?.selectionEnd ?? pattern.length
    onChange({ pattern: pattern.slice(0, start) + text + pattern.slice(end) })
    requestAnimationFrame(() => {
      el?.focus()
      el?.setSelectionRange(start + text.length, start + text.length)
    })
  }

  // Keep the colored layer aligned when a long pattern scrolls inside the input.
  const syncScroll = () => {
    if (backdrop.current && input.current) {
      backdrop.current.scrollLeft = input.current.scrollLeft
    }
  }

  return (
    <section className="card" aria-labelledby="pattern-heading">
      <h2 id="pattern-heading">2 · How are your files named now?</h2>
      <div className="row">
        <div className="pattern-box">
          <div className="pattern-backdrop mono" ref={backdrop} aria-hidden="true">
            {tokenizePattern(pattern, regex).map((token, i) => (
              <span key={i} className={token.kind === null ? undefined : tokenClass(token.kind)}>
                {token.text}
              </span>
            ))}
          </div>
          <input
            ref={input}
            className="pattern-input mono"
            aria-label="Pattern"
            value={pattern}
            placeholder={
              regex
                ? '(?P<show>.+?)\\.S(?P<season>\\d+)E(?P<episode>\\d+)'
                : '{show}.S{season}E{episode}*'
            }
            spellCheck={false}
            autoComplete="off"
            onChange={(e) => onChange({ pattern: e.target.value })}
            onScroll={syncScroll}
            onSelect={syncScroll}
          />
        </div>
        <Segmented
          label="Pattern syntax"
          value={regex ? 'regex' : 'template'}
          options={[
            { value: 'template', label: 'Template' },
            { value: 'regex', label: 'Regex' },
          ]}
          onChange={(v) => onChange({ regex: v === 'regex' })}
        />
      </div>
      <div className="chips">
        {FIELDS.map((field) => (
          <button
            key={field}
            type="button"
            className={`chip ${fieldClass(field)}`}
            title={`Insert {${field}}`}
            onClick={() => insert(regex ? regexGroup(field) : `{${field}}`)}
          >
            {`{${field}}`}
          </button>
        ))}
        {!regex && (
          <button
            type="button"
            className="chip f-wild"
            title="Insert *"
            onClick={() => insert('*')}
          >
            * anything
          </button>
        )}
        <button
          type="button"
          className="chip muted"
          aria-expanded={helpOpen}
          onClick={() => setHelpOpen((open) => !open)}
        >
          ? Pattern help
        </button>
      </div>
      <PatternStatus plan={plan} error={error} loading={loading} waitingFor={waitingFor} />
      {helpOpen && <PatternHelp onClose={() => setHelpOpen(false)} />}
    </section>
  )
}

const NUMBER_FIELDS = new Set(['season', 'episode', 'episode_end'])

function regexGroup(field: string): string {
  if (field === 'year') return '(?P<year>\\d{4})'
  return NUMBER_FIELDS.has(field) ? `(?P<${field}>\\d+)` : `(?P<${field}>.+?)`
}

function tokenClass(kind: string): string {
  if (kind === '*') return 'f-wild'
  const known = (FIELDS as readonly string[]).includes(kind)
  return known ? fieldClass(kind) : 'f-unknown'
}

function PatternStatus({
  plan,
  error,
  loading,
  waitingFor,
}: Pick<Props, 'plan' | 'error' | 'loading' | 'waitingFor'>) {
  let content
  if (waitingFor) content = <span>{waitingFor}</span>
  else if (error) content = <span className="bad">✗ {error}</span>
  else if (plan) {
    content = (
      <>
        <span className="ok">✓ {plan.kind === 'movie' ? 'Movie' : 'Episode'} pattern</span>
        <span>
          Matches{' '}
          <b className="strong">
            {plan.videos_matched} of {plan.videos_total}
          </b>{' '}
          {plan.videos_total === 1 ? 'video' : 'videos'}
        </span>
      </>
    )
  } else content = <span>Checking…</span>
  return (
    <div className="status" role="status" aria-busy={loading}>
      {content}
      {loading && plan && <span className="muted">updating…</span>}
    </div>
  )
}
