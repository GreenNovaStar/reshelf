import { useStoredState } from '../storage'
import { FoldersCard } from './newrun/FoldersCard'
import { DEFAULT_SETTINGS, SETTINGS_KEY, validSettings } from './newrun/settings'

export function NewRunPage() {
  const [settings, update] = useStoredState(SETTINGS_KEY, DEFAULT_SETTINGS, validSettings)

  return (
    <main className="page">
      <header className="page-header">
        <h1>New run</h1>
        <span className="sub">Describe your files, check the preview, then build the library.</span>
      </header>
      <div className="content">
        <FoldersCard settings={settings} onChange={update} />
      </div>
    </main>
  )
}
