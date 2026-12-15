import { useEffect, useState } from 'react'
import { api, RUNS_CHANGED, type Info } from './api'
import { HistoryPage } from './pages/HistoryPage'
import { NewRunPage } from './pages/NewRunPage'
import { useRoute, type Route } from './route'

const NAV: { route: Route; label: string }[] = [
  { route: 'new', label: 'New run' },
  { route: 'history', label: 'History' },
]

export function App() {
  const route = useRoute()
  const [info, setInfo] = useState<Info | null>(null)
  const [runCount, setRunCount] = useState<number | null>(null)

  useEffect(() => {
    api.info().then(setInfo, () => setInfo(null))
  }, [])

  // Refresh the History count on page changes and whenever runs change.
  useEffect(() => {
    const refresh = () =>
      api.runs().then(
        (runs) => setRunCount(runs.length),
        () => setRunCount(null),
      )
    void refresh()
    window.addEventListener(RUNS_CHANGED, refresh)
    return () => window.removeEventListener(RUNS_CHANGED, refresh)
  }, [route])

  return (
    <div className="app">
      <nav className="sidebar" aria-label="Main">
        <div className="logo">
          re<span>shelf</span>
        </div>
        {NAV.map((item) => (
          <a
            key={item.route}
            href={`#/${item.route === 'new' ? '' : item.route}`}
            className={`nav${route === item.route ? ' active' : ''}`}
            aria-current={route === item.route ? 'page' : undefined}
          >
            {item.label}
            {item.route === 'history' && runCount !== null && (
              <span className="count">{runCount}</span>
            )}
          </a>
        ))}
        <div className="sidebar-foot">
          {info ? (
            <>
              <div>Journal: {info.journal}</div>
              <div>v{info.version}</div>
            </>
          ) : (
            'Not connected to reshelf'
          )}
        </div>
      </nav>
      {route === 'history' ? <HistoryPage /> : <NewRunPage />}
    </div>
  )
}
