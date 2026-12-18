import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ConfirmDialog } from './ConfirmDialog'

function renderDialog(props: { danger?: boolean; confirmDisabled?: boolean } = {}) {
  const onConfirm = vi.fn()
  const onCancel = vi.fn()
  const view = render(
    <>
      <input aria-label="Behind the dialog" />
      <ConfirmDialog
        title="Do it?"
        confirmLabel="Do it"
        onConfirm={onConfirm}
        onCancel={onCancel}
        {...props}
      >
        <p>Body</p>
      </ConfirmDialog>
    </>,
  )
  return { ...view, onConfirm, onCancel }
}

describe('ConfirmDialog', () => {
  it('focuses the confirm button for ordinary dialogs', () => {
    renderDialog()
    expect(screen.getByRole('button', { name: 'Do it' })).toHaveFocus()
  })

  it('focuses Cancel for danger dialogs, so a stray Enter does nothing harmful', () => {
    renderDialog({ danger: true })
    expect(screen.getByRole('button', { name: 'Cancel' })).toHaveFocus()
  })

  it('ignores auto-repeated Enter and Space, e.g. a key held down from the button that opened it', () => {
    renderDialog()
    const confirm = screen.getByRole('button', { name: 'Do it' })
    // fireEvent returns false when the default action (clicking the button) was prevented.
    expect(fireEvent.keyDown(confirm, { key: 'Enter', repeat: true })).toBe(false)
    expect(fireEvent.keyDown(confirm, { key: ' ', repeat: true })).toBe(false)
    expect(fireEvent.keyDown(confirm, { key: 'Enter' })).toBe(true)
  })

  it('makes the rest of the page inert while open, and restores it after', () => {
    const { unmount, container } = renderDialog()
    expect(container).toHaveAttribute('inert')
    expect(screen.getByRole('alertdialog').closest('[inert]')).toBeNull()
    unmount()
    expect(container).not.toHaveAttribute('inert')
  })

  it('can disable confirming', () => {
    const { onConfirm } = renderDialog({ confirmDisabled: true })
    const confirm = screen.getByRole('button', { name: 'Do it' })
    expect(confirm).toBeDisabled()
    fireEvent.click(confirm)
    expect(onConfirm).not.toHaveBeenCalled()
  })
})
