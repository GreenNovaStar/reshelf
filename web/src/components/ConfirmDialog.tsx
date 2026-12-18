import { useEffect, useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'

interface Props {
  title: string
  children: ReactNode
  confirmLabel: string
  danger?: boolean
  busy?: boolean
  /** Keep the dialog open but refuse to confirm, e.g. when what it describes is out of date. */
  confirmDisabled?: boolean
  onConfirm: () => void
  onCancel: () => void
}

export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  danger = false,
  busy = false,
  confirmDisabled = false,
  onConfirm,
  onCancel,
}: Props) {
  const backdrop = useRef<HTMLDivElement>(null)
  const confirm = useRef<HTMLButtonElement>(null)
  const cancel = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    // Danger dialogs start on Cancel, so Enter alone never undoes anything.
    ;(danger ? cancel : confirm).current?.focus()
    // Make the page behind the dialog unreachable (Tab, clicks, screen readers), so
    // nothing can change the inputs this dialog describes while it's open.
    const others = [...document.body.children].filter(
      (el) => el !== backdrop.current && !el.hasAttribute('inert'),
    )
    for (const el of others) el.setAttribute('inert', '')
    return () => {
      for (const el of others) el.removeAttribute('inert')
    }
    // Only on open: focus shouldn't jump when props change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return createPortal(
    <div ref={backdrop} className="modal-backdrop" onMouseDown={busy ? undefined : onCancel}>
      <div
        className="modal confirm"
        role="alertdialog"
        aria-modal="true"
        aria-label={title}
        onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => {
          // A key held down on the button that opened this dialog auto-repeats into it.
          if (e.repeat && (e.key === 'Enter' || e.key === ' ')) e.preventDefault()
          else if (e.key === 'Escape' && !busy) onCancel()
        }}
      >
        <h2>{title}</h2>
        <div className="confirm-body">{children}</div>
        <div className="modal-foot">
          <button ref={cancel} type="button" className="btn" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button
            ref={confirm}
            type="button"
            className={`btn ${danger ? 'danger' : 'primary'}`}
            onClick={onConfirm}
            disabled={busy || confirmDisabled}
          >
            {busy ? 'Working…' : confirmLabel}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  )
}
