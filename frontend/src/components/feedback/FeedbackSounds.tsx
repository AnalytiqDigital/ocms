import { useEffect } from 'react'

import { playGunshotSound } from '@/lib/feedbackSound'

const BUTTON_SELECTOR =
  'button, input[type="button"], input[type="submit"], input[type="reset"], [role="button"]'
const ERROR_SELECTOR = '[role="alert"], [aria-invalid="true"]'

function hasErrorSignal(element: Element): boolean {
  if (element.matches('[aria-invalid="true"]')) {
    return true
  }

  return (
    element.matches('[role="alert"]') &&
    Boolean(element.textContent?.trim())
  )
}

function containsErrorSignal(node: Node): boolean {
  if (!(node instanceof Element)) {
    return false
  }

  if (hasErrorSignal(node)) {
    return true
  }

  return Array.from(node.querySelectorAll(ERROR_SELECTOR)).some(
    hasErrorSignal,
  )
}

function installFeedbackSounds(): () => void {
  const handleClick = (event: MouseEvent) => {
    if (
      event.target instanceof Element &&
      event.target.closest(BUTTON_SELECTOR)
    ) {
      playGunshotSound()
    }
  }

  const handleInvalid = () => playGunshotSound()
  const handleRuntimeError = () => playGunshotSound()

  const observer = new MutationObserver((mutations) => {
    const hasError = mutations.some((mutation) => {
      if (mutation.type === 'attributes') {
        return (
          mutation.target instanceof Element &&
          hasErrorSignal(mutation.target)
        )
      }

      if (Array.from(mutation.addedNodes).some(containsErrorSignal)) {
        return true
      }

      const target =
        mutation.target instanceof Element
          ? mutation.target
          : mutation.target.parentElement
      const alert = target?.closest('[role="alert"]')

      return Boolean(alert && hasErrorSignal(alert))
    })

    if (hasError) {
      playGunshotSound()
    }
  })

  document.addEventListener('click', handleClick, true)
  document.addEventListener('invalid', handleInvalid, true)
  window.addEventListener('error', handleRuntimeError)
  window.addEventListener('unhandledrejection', handleRuntimeError)

  observer.observe(document.getElementById('root') ?? document.body, {
    attributes: true,
    attributeFilter: ['aria-invalid', 'role'],
    childList: true,
    characterData: true,
    subtree: true,
  })

  return () => {
    document.removeEventListener('click', handleClick, true)
    document.removeEventListener('invalid', handleInvalid, true)
    window.removeEventListener('error', handleRuntimeError)
    window.removeEventListener('unhandledrejection', handleRuntimeError)
    observer.disconnect()
  }
}

export function FeedbackSounds() {
  useEffect(() => installFeedbackSounds(), [])

  return null
}
