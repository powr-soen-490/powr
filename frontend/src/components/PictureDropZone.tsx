// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useRef, useState } from 'react'
import { Trash, UploadSimple } from '@phosphor-icons/react'

// A dashed area to drop a picture on or click to choose one, with a trash button once there is
// a picture. Used for the restaurant photo in Settings and ingredient pictures on Vendors.
export function PictureDropZone({
  subject,
  hasPicture,
  removeLabel,
  onPick,
  onRemove,
}: {
  // What is being uploaded, e.g. "restaurant photo": "Drag and drop a restaurant photo".
  subject: string
  hasPicture: boolean
  removeLabel: string
  onPick: (file: File) => void
  onRemove: () => void
}) {
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  return (
    <div className="picture-drop">
      <button
        type="button"
        className={`picture-dropzone${dragging ? ' dragging' : ''}`}
        onClick={() => input.current?.click()}
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          const file = event.dataTransfer.files[0]
          if (file) onPick(file)
        }}
      >
        <UploadSimple size={22} aria-hidden="true" />
        <span>
          <strong>
            Drag and drop {hasPicture ? 'a new' : 'a'} {subject}
          </strong>
          <span className="label">or click here to upload. A square photo works best.</span>
        </span>
      </button>
      <input
        ref={input}
        type="file"
        accept="image/*"
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = '' // So choosing the same file again still triggers a change.
          if (file) onPick(file)
        }}
      />
      {hasPicture && (
        <button
          type="button"
          className="btn btn-icon btn-ghost picture-remove"
          aria-label={removeLabel}
          title={removeLabel}
          onClick={onRemove}
        >
          <Trash size={20} aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
