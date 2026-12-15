const FIELD_ROWS: [string, string][] = [
  ['{show}', 'Series name (episodes). Dots and underscores become spaces.'],
  ['{season}', 'Season number. Defaults to 1 if the pattern has none.'],
  ['{episode}', 'Episode number (required for episodes).'],
  ['{episode_end}', 'Last episode of a multi-episode file, e.g. the 02 in S01E01-E02.'],
  ['{episode_title}', 'Episode name (optional).'],
  ['{title}', 'Movie title (movies).'],
  ['{year}', 'Four-digit year.'],
  ['*', 'Anything (ignored).'],
]

const EXAMPLES: [string, string][] = [
  ['Lost.S01E02.720p.mkv', '{show}.S{season}E{episode}*'],
  ['[Group] Frieren - 07 [1080p].mkv', '[*] {show} - {episode} *'],
  ['Lost S01E01-E02 - Pilot.mkv', '{show} S{season}E{episode}-E{episode_end} - {episode_title}'],
  ['Severance/Season 2/sev.e03.mkv', '{show}/Season {season}/*E{episode}*'],
  ['Heat (1995) 1080p.mkv', '{title} ({year})*'],
]

export function PatternHelp({ onClose }: { onClose: () => void }) {
  return (
    <div className="pattern-help" role="region" aria-label="Pattern help">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <b>Writing a pattern</b>
        <button type="button" className="btn small" onClick={onClose}>
          Close
        </button>
      </div>
      <p>
        Describe how your files are named <b>now</b>. A template must match the whole file name
        (without the extension), ignoring case. Everything other than fields and <code>*</code> is
        matched literally. Include <code>/</code> to match folder names too.
      </p>
      <div className="help-grid">
        <table>
          <tbody>
            {FIELD_ROWS.map(([field, text]) => (
              <tr key={field}>
                <td className="mono">{field}</td>
                <td>{text}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <table>
          <thead>
            <tr>
              <th>Your files look like</th>
              <th>Pattern</th>
            </tr>
          </thead>
          <tbody>
            {EXAMPLES.map(([file, pattern]) => (
              <tr key={file}>
                <td className="mono">{file}</td>
                <td className="mono">{pattern}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        For anything trickier, switch to Regex and use Python named groups like{' '}
        <code>(?P&lt;show&gt;.+?)</code>. Regexes search anywhere in the name unless you anchor them
        with <code>^</code> and <code>$</code>.
      </p>
    </div>
  )
}
