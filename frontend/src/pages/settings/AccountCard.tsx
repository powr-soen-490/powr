// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useRef, useState, type ReactNode } from 'react'
import { PencilSimple, Trash, UploadSimple } from '@phosphor-icons/react'
import type { AuthUser } from '../../api/auth'
import { initials } from '../../lib/initials'
import { PictureError, restaurantPictureKey, savePicture, squarePicture, usePicture } from '../../lib/pictures'
import { saveFirstName, useFirstName } from '../../lib/profile'

// The restaurant photo (or initials) and the user's first name are kept in this browser until
// the account API stores them (#192).

function Avatar({ photo, name }: { photo: string | null; name: string }) {
  return <span className="st-avatar" aria-hidden="true">{photo ? <img src={photo} alt="" /> : initials(name)}</span>
}

// Edit mode only: a dashed area to drop a picture on, or click to choose one.
function PhotoDropZone({ hasPhoto, onPick }: { hasPhoto: boolean; onPick: (file: File) => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  return (
    <>
      <button
        type="button"
        className={`st-dropzone${dragging ? ' dragging' : ''}`}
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
          <strong>Drag and drop {hasPhoto ? 'a new' : 'a'} restaurant photo</strong>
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
    </>
  )
}

function Facts({ user, name }: { user: AuthUser; name: ReactNode }) {
  return (
    <dl className="st-facts">
      {user.restaurant_name && <div><dt>Restaurant</dt><dd>{user.restaurant_name}</dd></div>}
      <div><dt id="st-name-label">Name</dt><dd>{name}</dd></div>
      <div><dt>Role</dt><dd>{user.role === 'owner' ? 'Owner' : 'Kitchen manager'}</dd></div>
      <div><dt>Email</dt><dd>{user.email}</dd></div>
    </dl>
  )
}

// Edit mode keeps the view's layout: the name becomes a text box in place, the photo drop area
// appears underneath, and Edit turns into Cancel and Save. Nothing is kept until Save.
function AccountForm({ user, restaurant, savedPhoto, savedFirstName, onDone }: {
  user: AuthUser
  restaurant: string
  savedPhoto: string | null
  savedFirstName: string
  onDone: () => void
}) {
  const [photo, setPhoto] = useState(savedPhoto)
  const [firstName, setFirstName] = useState(savedFirstName)
  const [error, setError] = useState<string | null>(null)

  async function pick(file: File) {
    setError(null)
    try {
      setPhoto(await squarePicture(file, 160))
    } catch (problem) {
      setError(problem instanceof PictureError ? problem.message : 'That picture could not be opened. Try a JPG or PNG.')
    }
  }

  return (
    <form
      className="st-account-form"
      aria-labelledby="st-account"
      onSubmit={(event) => {
        event.preventDefault()
        if (photo !== savedPhoto && !savePicture(restaurantPictureKey(user.restaurant_id), photo)) {
          setError('This browser has no room left to keep the photo.')
          return
        }
        saveFirstName(user.user_id, firstName)
        onDone()
      }}
    >
      <header className="st-card-head">
        <h2 id="st-account">Restaurant &amp; account</h2>
        <div className="actions">
          <button type="button" className="btn btn-secondary" onClick={onDone}>Cancel</button>
          <button type="submit" className="btn btn-primary">Save</button>
        </div>
      </header>
      <div className="st-account-body">
        <Avatar photo={photo} name={restaurant} />
        <Facts
          user={user}
          name={(
            <input
              className="input input-compact st-name-input"
              aria-labelledby="st-name-label"
              autoComplete="given-name"
              placeholder="e.g. Marco"
              maxLength={50}
              value={firstName}
              onChange={(event) => setFirstName(event.target.value)}
            />
          )}
        />
      </div>
      <div className="st-photo-edit">
        <PhotoDropZone hasPhoto={Boolean(photo)} onPick={(file) => void pick(file)} />
        {photo && (
          <button type="button" className="btn btn-icon btn-ghost st-photo-remove" aria-label="Remove photo" title="Remove photo" onClick={() => setPhoto(null)}>
            <Trash size={20} aria-hidden="true" />
          </button>
        )}
      </div>
      {error && <p role="alert" className="field-error">{error}</p>}
    </form>
  )
}

export function AccountCard({ user }: { user: AuthUser }) {
  const [editing, setEditing] = useState(false)
  const photo = usePicture(restaurantPictureKey(user.restaurant_id))
  const firstName = useFirstName(user.user_id)
  const restaurant = user.restaurant_name ?? user.email

  return (
    <section className="card st-card" aria-labelledby="st-account">
      {editing ? (
        <AccountForm user={user} restaurant={restaurant} savedPhoto={photo} savedFirstName={firstName} onDone={() => setEditing(false)} />
      ) : (
        <>
          <header className="st-card-head">
            <h2 id="st-account">Restaurant &amp; account</h2>
            <button type="button" className="btn btn-secondary" onClick={() => setEditing(true)}>
              <PencilSimple size={18} aria-hidden="true" /> Edit
            </button>
          </header>
          <div className="st-account-body">
            <Avatar photo={photo} name={restaurant} />
            <Facts user={user} name={firstName || <span className="st-empty">Not added</span>} />
          </div>
        </>
      )}
    </section>
  )
}
