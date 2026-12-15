// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState, type UIEvent } from 'react'
import { EULA_EFFECTIVE, EULA_INTRO, EULA_SECTIONS, EULA_VERSION } from '../../lib/eula'
import './EulaDialog.css'

interface EulaDialogProps {
  onAccept: () => void
  onDecline: () => void
  onDismiss: () => void
}

// Within this many pixels of the bottom counts as having read to the end.
const END_TOLERANCE_PX = 8

function hasReachedEnd(element: HTMLElement): boolean {
  return element.scrollTop + element.clientHeight >= element.scrollHeight - END_TOLERANCE_PX
}

// The agreement itself lives in lib/eula.ts, with its version.
function AgreementText() {
  return (
    <div className="eula-text">
      <p className="eula-effective">
        Version {EULA_VERSION} · in effect from {EULA_EFFECTIVE}
      </p>
      <p>{EULA_INTRO}</p>
      {EULA_SECTIONS.map((section) => (
        <section key={section.title}>
          <h3>{section.title}</h3>
          {section.blocks.map((block, index) =>
            typeof block === 'string' ? (
              <p key={index}>{block}</p>
            ) : (
              <ul key={index}>
                {block.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            ),
          )}
        </section>
      ))}
    </div>
  )
}

// Modal showing the End User License Agreement.
function EulaDialog({ onAccept, onDecline, onDismiss }: EulaDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const bodyRef = useRef<HTMLDivElement>(null)
  const [readToEnd, setReadToEnd] = useState(false)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    const opener = document.activeElement
    dialog.showModal()
    if (bodyRef.current && hasReachedEnd(bodyRef.current)) setReadToEnd(true)
    return () => {
      dialog.close()
      if (opener instanceof HTMLElement) opener.focus()
    }
  }, [])

  function handleScroll(event: UIEvent<HTMLDivElement>) {
    if (!readToEnd && hasReachedEnd(event.currentTarget)) setReadToEnd(true)
  }

  return (
    <dialog
      ref={dialogRef}
      className="eula-dialog"
      aria-labelledby="eula-title"
      onCancel={(event) => {
        event.preventDefault()
        onDismiss()
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onDismiss()
      }}
    >
      <div className="eula-content">
        <h2 id="eula-title" className="eula-title">
          End User License Agreement
        </h2>

        <div
          ref={bodyRef}
          className="eula-body"
          tabIndex={0}
          role="region"
          aria-label="Agreement text"
          onScroll={handleScroll}
        >
          <AgreementText />
        </div>

        {!readToEnd && <p className="eula-hint">Scroll to the end to accept.</p>}

        <div className="eula-actions">
          <button type="button" className="eula-button eula-button--secondary" onClick={onDecline}>
            Decline
          </button>
          <button
            type="button"
            className="eula-button eula-button--primary"
            disabled={!readToEnd}
            onClick={onAccept}
          >
            Accept
          </button>
        </div>
      </div>
    </dialog>
  )
}

export default EulaDialog
