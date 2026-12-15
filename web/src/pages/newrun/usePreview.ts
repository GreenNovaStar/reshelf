import { useEffect, useState } from 'react'
import { api, ApiError, type Plan, type PlanRequest } from '../../api'

export interface PreviewState {
  plan: Plan | null
  error: string | null
  loading: boolean
}

export const PREVIEW_DELAY_MS = 300

interface Result {
  key: string
  plan: Plan | null
  error: string | null
}

/**
 * Preview `request` as it changes: waits for typing to pause, and cancels requests
 * that are superseded so an old answer never overwrites a newer one. While a new
 * preview loads, the previous one stays visible. Pass null when there isn't enough
 * input to preview yet. Changing `refreshKey` re-runs the same request.
 */
export function usePreview(request: PlanRequest | null, refreshKey = 0): PreviewState {
  const [result, setResult] = useState<Result | null>(null)
  const key = request ? `${refreshKey}:${JSON.stringify(request)}` : null

  useEffect(() => {
    if (key === null) return
    const body = JSON.parse(key.slice(key.indexOf(':') + 1)) as PlanRequest
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api.preview(body, controller.signal).then(
        (plan) => setResult({ key, plan, error: null }),
        (e: unknown) => {
          if (controller.signal.aborted) return
          const error = e instanceof ApiError ? e.message : "Couldn't reach reshelf."
          setResult({ key, plan: null, error })
        },
      )
    }, PREVIEW_DELAY_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [key])

  if (key === null) return { plan: null, error: null, loading: false }
  return {
    plan: result?.plan ?? null,
    error: result?.error ?? null,
    loading: result?.key !== key,
  }
}
