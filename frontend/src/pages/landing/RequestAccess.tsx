// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Check, EnvelopeSimple } from '@phosphor-icons/react'
import { Trans, useTranslation } from 'react-i18next'
import { submitAccessRequest, type AccessRequestForm } from '../../api/accessRequests'
import { trackEvent } from '../../lib/usage'
import wordmark from '../../assets/brand/powr-wordmark-white.png'
import { SectionIntro } from './SectionIntro'

const CONTACT_EMAIL = 'powrcapstone@gmail.com'

// The server's limits (OwnerAccessRequest in backend/app/schemas/access_requests.py). The
// browser enforces them too, because the form thanks the visitor even when the server refuses a
// request, so a too-long field would otherwise lose the request without anyone knowing.
const MAX_LENGTH = { name: 200, email: 254, restaurant: 200, city: 100, website: 500, note: 2000 }

function text(data: FormData, field: string): string {
  const value = data.get(field)
  return typeof value === 'string' ? value.trim() : ''
}

function optional(data: FormData, field: string): string | null {
  return text(data, field) || null
}

function readRequest(form: HTMLFormElement): AccessRequestForm {
  const data = new FormData(form)
  return {
    name: text(data, 'name'),
    email: text(data, 'email'),
    restaurant_name: text(data, 'restaurant'),
    city: text(data, 'city'),
    pos: data.get('pos') === 'other' ? 'other' : 'toast',
    website: optional(data, 'website'),
    note: optional(data, 'note'),
    company_fax: String(data.get('company_fax') ?? ''),
  }
}

function Field({
  label,
  name,
  type = 'text',
  inputMode,
  autoComplete,
  placeholder,
  maxLength,
  required = true,
}: {
  label: string
  name: string
  type?: string
  inputMode?: 'url'
  autoComplete?: string
  placeholder?: string
  maxLength: number
  required?: boolean
}) {
  const { t } = useTranslation()
  return (
    <label className="landing-field">
      <span>
        {label}
        {!required && <span className="landing-optional"> {t('request.form.optional')}</span>}
      </span>
      <input
        className="input"
        type={type}
        inputMode={inputMode}
        name={name}
        autoComplete={autoComplete}
        placeholder={placeholder}
        maxLength={maxLength}
        required={required}
      />
    </label>
  )
}

function AccessForm({ onSent }: { onSent: () => void }) {
  const { t } = useTranslation()
  const [sending, setSending] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    if (!form.reportValidity()) return
    // Counted for every submission (#231), whether or not the server saves it.
    trackEvent('access_request_submitted')
    setSending(true)
    try {
      await submitAccessRequest(readRequest(form))
    } catch {
      // The visitor always gets the same answer, so the form never tells anyone whether an
      // email already has an account or a request (#231).
    }
    onSent()
  }

  return (
    <form
      className="landing-form"
      aria-label={t('request.form.label')}
      onSubmit={(event) => void handleSubmit(event)}
    >
      <div className="landing-form-row">
        <Field
          label={t('request.form.name')}
          name="name"
          autoComplete="name"
          maxLength={MAX_LENGTH.name}
          placeholder={t('request.form.namePlaceholder')}
        />
        <Field
          label={t('request.form.email')}
          name="email"
          type="email"
          autoComplete="email"
          maxLength={MAX_LENGTH.email}
          placeholder={t('request.form.emailPlaceholder')}
        />
      </div>
      <div className="landing-form-row">
        <Field
          label={t('request.form.restaurant')}
          name="restaurant"
          autoComplete="organization"
          maxLength={MAX_LENGTH.restaurant}
        />
        <Field
          label={t('request.form.city')}
          name="city"
          autoComplete="address-level2"
          maxLength={MAX_LENGTH.city}
        />
      </div>
      <fieldset className="landing-fieldset">
        <legend>{t('request.form.pos')}</legend>
        <div className="landing-radios">
          <label className="landing-radio">
            <input type="radio" name="pos" value="toast" defaultChecked />
            {t('request.form.toast')}
          </label>
          <label className="landing-radio">
            <input type="radio" name="pos" value="other" />
            {t('request.form.otherPos')}
          </label>
        </div>
      </fieldset>
      {/* Text, not type="url": people type "www.myresto.com" without https://. */}
      <Field
        label={t('request.form.website')}
        name="website"
        inputMode="url"
        autoComplete="url"
        maxLength={MAX_LENGTH.website}
        placeholder="www.yourrestaurant.com"
        required={false}
      />
      <label className="landing-field">
        <span>
          {t('request.form.note')}
          <span className="landing-optional"> {t('request.form.optional')}</span>
        </span>
        <textarea
          className="input landing-textarea"
          name="note"
          rows={3}
          maxLength={MAX_LENGTH.note}
          placeholder={t('request.form.notePlaceholder')}
        />
      </label>
      {/* Honeypot: hidden from people and screen readers, left for bots to fill in. */}
      <input
        className="landing-honeypot"
        type="text"
        name="company_fax"
        tabIndex={-1}
        autoComplete="off"
        aria-hidden="true"
      />
      <button type="submit" className="btn btn-primary landing-btn-large" disabled={sending}>
        {sending ? t('request.form.sending') : t('request.form.submit')}
      </button>
      <p className="landing-form-note">{t('request.form.privacy')}</p>
    </form>
  )
}

function Thanks() {
  const { t } = useTranslation()
  const heading = useRef<HTMLHeadingElement>(null)
  // Focus moves to the answer once, so screen readers and keyboards land on it.
  useEffect(() => heading.current?.focus(), [])
  return (
    <div className="landing-form landing-thanks" role="status">
      <span className="landing-thanks-icon" aria-hidden="true">
        <Check size={22} weight="bold" />
      </span>
      <h3 ref={heading} tabIndex={-1} className="landing-h3">
        {t('request.thanks')}
      </h3>
      <p>{t('request.thanksBody')}</p>
    </div>
  )
}

// The request-access band: why to ask, then the form (sent through submitAccessRequest).
export function RequestAccess() {
  const { t } = useTranslation()
  const [sent, setSent] = useState(false)
  const points = t('request.points', { returnObjects: true }) as string[]
  return (
    <section id="request" className="landing-section landing-dark" aria-labelledby="request-title">
      <div className="landing-container landing-request">
        <div className="landing-request-text">
          <SectionIntro
            id="request-title"
            eyebrow={t('request.eyebrow')}
            title={
              // The brand's own wordmark in place of the word "powr".
              <Trans
                i18nKey="request.title"
                components={{
                  1: <img className="landing-wordmark-inline" src={wordmark} alt="POWR" />,
                }}
              />
            }
            lead={t('request.lead')}
          />
          <ul className="landing-request-points">
            {points.map((point) => (
              <li key={point}>
                <Check size={18} weight="bold" aria-hidden="true" />
                {point}
              </li>
            ))}
            <li>
              <EnvelopeSimple size={18} aria-hidden="true" />
              <span>
                <Trans
                  i18nKey="request.questions"
                  components={{ 1: <a href={`mailto:${CONTACT_EMAIL}`} /> }}
                />
              </span>
            </li>
          </ul>
        </div>
        {sent ? <Thanks /> : <AccessForm onSent={() => setSent(true)} />}
      </div>
    </section>
  )
}
