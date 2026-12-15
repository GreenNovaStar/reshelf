import { useSyncExternalStore } from 'react'

// Hash routing keeps every GUI URL under "/", so GUI paths never collide with API routes.
export type Route = 'new' | 'history'

function parts(hash: string): string[] {
  return hash.replace(/^#\/?/, '').split('/')
}

export function parseRoute(hash: string): Route {
  return parts(hash)[0] === 'history' ? 'history' : 'new'
}

/** The run in "#/history/<id>", or null. */
export function parseRunId(hash: string): number | null {
  const [page, id] = parts(hash)
  return page === 'history' && /^\d+$/.test(id ?? '') ? Number(id) : null
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener('hashchange', onChange)
  return () => window.removeEventListener('hashchange', onChange)
}

function useHash(): string {
  return useSyncExternalStore(subscribe, () => window.location.hash)
}

export function useRoute(): Route {
  return parseRoute(useHash())
}

export function useRunId(): number | null {
  return parseRunId(useHash())
}
