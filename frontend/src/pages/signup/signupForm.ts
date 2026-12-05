// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import {
  validateEmail,
  validateEula,
  validateNewPassword,
  validateRestaurantName,
} from '../../lib/validation'

export type Field = 'restaurantName' | 'email' | 'password' | 'eula'
export type FieldErrors = Record<Field, string | null>

export const NO_ERRORS: FieldErrors = { restaurantName: null, email: null, password: null, eula: null }

export interface SignupValues {
  restaurantName: string
  email: string
  password: string
  eulaAccepted: boolean
}

export function validateSignup(values: SignupValues): FieldErrors {
  return {
    restaurantName: validateRestaurantName(values.restaurantName),
    email: validateEmail(values.email),
    password: validateNewPassword(values.password),
    eula: validateEula(values.eulaAccepted),
  }
}

// The first field with an error, in the order they appear on the form.
export function firstInvalid(errors: FieldErrors): Field | undefined {
  return (Object.keys(errors) as Field[]).find((field) => errors[field])
}
