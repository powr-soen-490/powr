// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useState, type ReactNode } from 'react'
import { PencilSimple } from '@phosphor-icons/react'
import type { AuthUser } from '../../api/auth'
import { PictureDropZone } from '../../components/PictureDropZone'
import { initials } from '../../lib/initials'
import {
  PictureError,
  restaurantPictureKey,
  savePicture,
  squarePicture,
  usePicture,
} from '../../lib/pictures'
import { saveFirstName, useFirstName } from '../../lib/profile'

// The restaurant photo (or initials) and the user's first name are kept in this browser until
// the account API stores them (#192).

function Avatar({ photo, name }: { photo: string | null; name: string }) {
  return (
    <span className="st-avatar" aria-hidden="true">
      {photo ? <img src={photo} alt="" /> : initials(name)}
    </span>
  )
}

function Facts({ user, name }: { user: AuthUser; name: ReactNode }) {
  return (
    <dl className="st-facts">
      {user.restaurant_name && (
        <div>
          <dt>Restaurant</dt>
          <dd>{user.restaurant_name}</dd>
        </div>
      )}
      <div>
        <dt id="st-name-label">Name</dt>
        <dd>{name}</dd>
      </div>
      {user.role && (
        <div>
          <dt>Role</dt>
          <dd>{user.role === 'owner' ? 'Owner' : 'Kitchen manager'}</dd>
        </div>
      )}
      <div>
        <dt>Email</dt>
        <dd className="st-email" title={user.email}>
          {user.email}
        </dd>
      </div>
    </dl>
  )
}

// Edit mode keeps the view's layout: the name becomes a text box in place, the photo drop area
// appears underneath, and Edit turns into Cancel and Save. Nothing is kept until Save.
// Without a current restaurant (pictureKey undefined) there is no restaurant photo to change.
function AccountForm({
  user,
  restaurant,
  pictureKey,
  savedPhoto,
  savedFirstName,
  onDone,
}: {
  user: AuthUser
  restaurant: string
  pictureKey: string | undefined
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
      setError(
        problem instanceof PictureError
          ? problem.message
          : 'That picture could not be opened. Try a JPG or PNG.',
      )
    }
  }

  return (
    <form
      className="st-account-form"
      aria-labelledby="st-account"
      onSubmit={(event) => {
        event.preventDefault()
        if (pictureKey && photo !== savedPhoto && !savePicture(pictureKey, photo)) {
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
          <button type="button" className="btn btn-secondary" onClick={onDone}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary">
            Save
          </button>
        </div>
      </header>
      <div className="st-account-body">
        <Avatar photo={photo} name={restaurant} />
        <Facts
          user={user}
          name={
            <input
              className="input input-compact st-name-input"
              aria-labelledby="st-name-label"
              autoComplete="given-name"
              placeholder="e.g. Marco"
              maxLength={50}
              value={firstName}
              onChange={(event) => setFirstName(event.target.value)}
            />
          }
        />
      </div>
      {pictureKey && (
        <PictureDropZone
          subject="restaurant photo"
          hasPicture={Boolean(photo)}
          removeLabel="Remove photo"
          onPick={(file) => void pick(file)}
          onRemove={() => setPhoto(null)}
        />
      )}
      {error && (
        <p role="alert" className="field-error">
          {error}
        </p>
      )}
    </form>
  )
}

export function AccountCard({ user }: { user: AuthUser }) {
  const [editing, setEditing] = useState(false)
  const pictureKey = user.restaurant_id ? restaurantPictureKey(user.restaurant_id) : undefined
  const photo = usePicture(pictureKey)
  const firstName = useFirstName(user.user_id) || user.first_name || ''
  const restaurant = user.restaurant_name ?? user.email

  return (
    <section className="card st-card" aria-labelledby="st-account">
      {editing ? (
        <AccountForm
          user={user}
          restaurant={restaurant}
          pictureKey={pictureKey}
          savedPhoto={photo}
          savedFirstName={firstName}
          onDone={() => setEditing(false)}
        />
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
