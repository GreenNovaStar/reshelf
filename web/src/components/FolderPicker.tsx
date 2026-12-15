import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { api, ApiError, type FolderListing } from '../api'

interface Props {
  title: string
  /** Folder to start in; falls back to the home folder if it can't be opened. */
  initialPath: string
  onSelect: (path: string) => void
  onClose: () => void
}

/**
 * Folder browser backed by GET /fs/list. Browsers can't reveal the real path of a
 * folder chosen with a native picker, so reshelf lists folders itself.
 */
export function FolderPicker({ title, initialPath, onSelect, onClose }: Props) {
  const [listing, setListing] = useState<FolderListing | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const dialog = useRef<HTMLDivElement>(null)
  // The starting folder is only used once; later navigation goes through open().
  const startPath = useRef(initialPath)

  async function open(path: string | undefined, fallbackToHome = false) {
    setLoading(true)
    try {
      setListing(await api.listFolders(path))
      setError(null)
    } catch (e) {
      if (fallbackToHome) {
        await open('~')
        return
      }
      setError(e instanceof ApiError ? e.message : "Couldn't reach reshelf.")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void open(startPath.current || '~', Boolean(startPath.current))
    dialog.current?.focus()
  }, [])

  const atTop = listing !== null && listing.path === null
  const goUp = () => void open(listing?.parent ?? undefined)

  // Rendered into <body> so it isn't styled or clipped by whatever opened it.
  return createPortal(
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div
        className="modal folder-picker"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        tabIndex={-1}
        ref={dialog}
        onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => e.key === 'Escape' && onClose()}
      >
        <div className="modal-head">
          <h2>{title}</h2>
          <div className="row">
            <button type="button" className="btn" onClick={() => void open(undefined)}>
              Computer
            </button>
            <button type="button" className="btn" onClick={() => void open(listing?.home ?? '~')}>
              Home
            </button>
            <button type="button" className="btn" onClick={goUp} disabled={atTop || !listing}>
              Up
            </button>
          </div>
        </div>
        <div className="picker-path mono" aria-live="polite">
          {atTop ? 'Computer' : (listing?.path ?? '')}
        </div>
        {error && <div className="error-banner">{error}</div>}
        <ul className="picker-list" aria-busy={loading}>
          {listing?.folders.map((folder) => (
            <li key={folder.path}>
              <button type="button" onClick={() => void open(folder.path)}>
                <span className="folder-icon" aria-hidden="true">
                  ▸
                </span>
                {folder.name}
              </button>
            </li>
          ))}
          {listing && listing.folders.length === 0 && !loading && (
            <li className="picker-empty">No folders here.</li>
          )}
        </ul>
        <div className="modal-foot">
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
          <button
            type="button"
            className="btn primary"
            disabled={!listing?.path}
            onClick={() => listing?.path && onSelect(listing.path)}
          >
            Select this folder
          </button>
        </div>
      </div>
    </div>,
    document.body,
  )
}
