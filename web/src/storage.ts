import { useEffect, useState } from 'react'

/**
 * State that survives page reloads, kept in localStorage under `key`.
 * Stored values only replace defaults of the same type, so a stale or hand-edited
 * entry can't put the app into a broken state.
 */
export function useStoredState<T extends Record<string, unknown>>(
  key: string,
  defaults: T,
  validate: (value: T) => T = (value) => value,
): [T, (update: Partial<T>) => void] {
  const [value, setValue] = useState<T>(() => validate(load(key, defaults)))

  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value))
    } catch {
      // Storage can be full or disabled; remembering settings is a convenience.
    }
  }, [key, value])

  return [value, (update) => setValue((current) => ({ ...current, ...update }))]
}

export function load<T extends Record<string, unknown>>(key: string, defaults: T): T {
  let stored: unknown
  try {
    stored = JSON.parse(localStorage.getItem(key) ?? 'null')
  } catch {
    return defaults
  }
  if (!stored || typeof stored !== 'object') return defaults
  const result: Record<string, unknown> = { ...defaults }
  for (const [name, fallback] of Object.entries(defaults)) {
    const candidate = (stored as Record<string, unknown>)[name]
    if (typeof candidate === typeof fallback) result[name] = candidate
  }
  return result as T
}
