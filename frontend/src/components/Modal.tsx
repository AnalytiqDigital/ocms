import { useEffect, useId, useRef, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { X } from 'lucide-react'

const WIDTHS = {
  md: 'sm:max-w-xl',
  lg: 'sm:max-w-2xl',
  xl: 'sm:max-w-4xl',
} as const

interface ModalProps {
  title: string
  description?: string
  eyebrow?: string
  width?: keyof typeof WIDTHS
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
}

export function Modal({
  title,
  description,
  eyebrow = 'Personnel registry',
  width = 'lg',
  onClose,
  children,
  footer,
}: ModalProps) {
  const titleId = useId()
  const panelRef = useRef<HTMLDivElement>(null)
  const onCloseRef = useRef(onClose)

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onCloseRef.current()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    panelRef.current?.focus()

    return () => {
      document.body.style.overflow = previousOverflow
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [])

  return createPortal(
    <div className="fixed inset-0 z-[70] flex items-end justify-center sm:items-center sm:p-4">
      <button
        type="button"
        className="absolute inset-0 z-0 bg-forest-950/60 backdrop-blur-[2px]"
        onClick={onClose}
        aria-label="Close dialog"
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={`relative z-10 flex max-h-[92svh] w-full flex-col overflow-hidden rounded-t-2xl border border-cream-200 bg-white shadow-[0_32px_80px_-24px_rgba(4,21,15,0.55)] outline-none sm:rounded-2xl ${WIDTHS[width]}`}
      >
        <header className="flex items-start justify-between gap-4 border-b border-cream-200 bg-cream-50/70 px-5 py-4 sm:px-6">
          <div>
            <p className="ocms-eyebrow">{eyebrow}</p>
            <h2
              id={titleId}
              className="mt-1 font-display text-2xl font-semibold tracking-tight text-forest-900"
            >
              {title}
            </h2>
            {description ? (
              <p className="mt-1 text-xs leading-5 text-ink-600">{description}</p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-cream-200 bg-white text-ink-500 transition-colors hover:border-gold-400 hover:text-forest-900"
            aria-label="Close dialog"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-5 sm:px-6">{children}</div>

        {footer ? (
          <footer className="border-t border-cream-200 bg-cream-50/60 px-5 py-4 sm:px-6">
            {footer}
          </footer>
        ) : null}
      </div>
    </div>,
    document.body,
  )
}
