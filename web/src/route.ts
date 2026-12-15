import { useSyncExternalStore } from 'react'

// Hash routing keeps every GUI URL under "/", so GUI paths never collide with API routes.
export type Route = 'new' | 'history'

export function parseRoute(hash: string): Route {
  return hash.replace(/^#\/?/, '').split('/')[0] === 'history' ? 'history' : 'new'
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener('hashchange', onChange)
  return () => window.removeEventListener('hashchange', onChange)
}

export function useRoute(): Route {
  return useSyncExternalStore(subscribe, () => parseRoute(window.location.hash))
}
