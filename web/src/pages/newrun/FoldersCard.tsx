import { useEffect, useId, useState } from 'react'
import { api, type Mode, type Preset } from '../../api'
import { FolderPicker } from '../../components/FolderPicker'
import { Segmented } from '../../components/Segmented'
import { MODE_HINTS } from './settings'

export interface FolderSettings {
  source: string
  dest: string
  preset: string
  mode: Mode
}

interface Props {
  settings: FolderSettings
  onChange: (update: Partial<FolderSettings>) => void
}

const PRESET_LABELS: Record<string, string> = {
  plex: 'Plex',
  jellyfin: 'Jellyfin / Emby',
  kodi: 'Kodi',
}

const MODES: { value: Mode; label: string }[] = [
  { value: 'link', label: 'Link' },
  { value: 'copy', label: 'Copy' },
  { value: 'rename', label: 'Rename' },
]

export function FoldersCard({ settings, onChange }: Props) {
  const [presets, setPresets] = useState<Preset[]>([])

  useEffect(() => {
    api.presets().then(setPresets, () => setPresets([]))
  }, [])

  const preset = presets.find((p) => p.name === settings.preset)
  // Descriptions look like "Plex: Show (Year)/..."; the hint is the example layout.
  const presetHint = preset?.description.replace(/^[^:]*:\s*/, '')

  return (
    <section className="card" aria-labelledby="folders-heading">
      <h2 id="folders-heading">1 · Folders &amp; layout</h2>
      <div className="grid2">
        <FolderField
          label="Your files (source)"
          pickerTitle="Choose the folder with your current files"
          value={settings.source}
          onChange={(source) => onChange({ source })}
        />
        <FolderField
          label="Library (destination)"
          pickerTitle="Choose where the library should go"
          value={settings.dest}
          fallbackStart={settings.source}
          onChange={(dest) => onChange({ dest })}
        />
        <div>
          <span className="label">Media server</span>
          <Segmented
            label="Media server"
            value={settings.preset}
            options={presets.map((p) => ({
              value: p.name,
              label: PRESET_LABELS[p.name] ?? p.name,
            }))}
            onChange={(name) => onChange({ preset: name })}
          />
          {presetHint && <div className="hint mono">{presetHint}</div>}
        </div>
        <div>
          <span className="label">Mode</span>
          <Segmented
            label="Mode"
            value={settings.mode}
            options={MODES}
            onChange={(mode) => onChange({ mode })}
          />
          <div className="hint">{MODE_HINTS[settings.mode]}</div>
        </div>
      </div>
    </section>
  )
}

interface FieldProps {
  label: string
  pickerTitle: string
  value: string
  /** Where the picker starts when this field is empty. */
  fallbackStart?: string
  onChange: (value: string) => void
}

function FolderField({ label, pickerTitle, value, fallbackStart, onChange }: FieldProps) {
  const id = useId()
  const [picking, setPicking] = useState(false)
  return (
    <div>
      <label className="label" htmlFor={id}>
        {label}
      </label>
      <div className="row">
        <input
          id={id}
          className="field mono"
          value={value}
          placeholder="Choose a folder or paste a path"
          spellCheck={false}
          onChange={(e) => onChange(e.target.value)}
        />
        <button type="button" className="btn" onClick={() => setPicking(true)}>
          Browse…
        </button>
      </div>
      {picking && (
        <FolderPicker
          title={pickerTitle}
          initialPath={value || fallbackStart || ''}
          onClose={() => setPicking(false)}
          onSelect={(path) => {
            onChange(path)
            setPicking(false)
          }}
        />
      )}
    </div>
  )
}
