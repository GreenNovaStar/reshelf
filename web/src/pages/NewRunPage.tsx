import { useState } from 'react'
import type { ApplyRequest } from '../api'
import { useStoredState } from '../storage'
import { ActionBar } from './newrun/ActionBar'
import { FoldersCard } from './newrun/FoldersCard'
import { PatternCard } from './newrun/PatternCard'
import { PreviewCard } from './newrun/PreviewCard'
import { DEFAULT_SETTINGS, missingInput, SETTINGS_KEY, validSettings } from './newrun/settings'
import { usePreview } from './newrun/usePreview'

export function NewRunPage() {
  const [settings, update] = useStoredState(SETTINGS_KEY, DEFAULT_SETTINGS, validSettings)
  const waitingFor = missingInput(settings)
  const [refresh, setRefresh] = useState(0)
  const request: ApplyRequest | null = waitingFor
    ? null
    : {
        source: settings.source.trim(),
        dest: settings.dest.trim(),
        pattern: settings.pattern,
        regex: settings.regex,
        preset: settings.preset,
        mode: settings.mode,
      }
  // Mode doesn't change the plan, so leave it out of the preview request.
  const previewRequest = request && { ...request, mode: undefined }
  const { plan, error, loading } = usePreview(previewRequest, refresh)

  return (
    <main className="page">
      <header className="page-header">
        <h1>New run</h1>
        <span className="sub">Describe your files, check the preview, then build the library.</span>
      </header>
      <div className="content">
        <FoldersCard settings={settings} onChange={update} />
        <PatternCard
          pattern={settings.pattern}
          regex={settings.regex}
          plan={plan}
          error={error}
          loading={loading}
          waitingFor={waitingFor}
          onChange={update}
        />
        <PreviewCard plan={plan} placeholder={waitingFor ?? error ?? 'Loading preview…'} />
      </div>
      <ActionBar
        request={request}
        plan={error ? null : plan}
        loading={loading}
        onChanged={() => setRefresh((n) => n + 1)}
      />
    </main>
  )
}
