// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import type { ReactNode } from 'react'

// A picture preview with Upload/Replace and Remove buttons, used for the restaurant photo
// and ingredient pictures. The file input hides behind its label, which looks like a button.
export function PictureInput({ title, help, preview, hasPicture, removeText, error, onPick, onRemove }: {
  title: string
  help: string
  preview: ReactNode
  hasPicture: boolean
  removeText: string
  error: string | null
  onPick: (file: File) => void
  onRemove: () => void
}) {
  return (
    <div className="picture-input">
      {preview}
      <div className="picture-input-text">
        <strong>{title}</strong>
        <span className="label">{help}</span>
        <div className="actions">
          <label className="btn btn-secondary picture-input-upload">
            {hasPicture ? 'Replace picture' : 'Upload picture'}
            <input
              type="file"
              accept="image/*"
              className="visually-hidden"
              aria-label={`${hasPicture ? 'Replace' : 'Upload'} ${title.toLowerCase()}`}
              onChange={(event) => {
                const file = event.target.files?.[0]
                event.target.value = '' // So choosing the same file again still triggers a change.
                if (file) onPick(file)
              }}
            />
          </label>
          {hasPicture && <button type="button" className="btn btn-ghost" onClick={onRemove}>{removeText}</button>}
        </div>
        {error && <span role="alert" className="field-error">{error}</span>}
      </div>
    </div>
  )
}
