// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import {
  passwordChecks,
  validateEmail,
  validateEula,
  validateNewPassword,
  validateFirstName,
  validateLastName,
  validatePassword,
  validateRestaurantName,
} from './validation'

describe('validateEmail', () => {
  it('requires an email', () => {
    expect(validateEmail('   ')).toBe('Enter your email address.')
  })

  it('rejects a malformed email', () => {
    expect(validateEmail('chef@restaurant')).toBe('Enter a valid email address.')
  })

  it('accepts a well-formed email', () => {
    expect(validateEmail(' chef@restaurant.com ')).toBeNull()
  })
})

describe('validatePassword', () => {
  it('requires a password', () => {
    expect(validatePassword('')).toBe('Enter your password.')
  })

  it('accepts any non-empty password', () => {
    expect(validatePassword('x')).toBeNull()
  })
})

describe('validateFirstName and validateLastName', () => {
  it('require a non-blank name', () => {
    expect(validateFirstName('   ')).toBe('Enter your first name.')
    expect(validateLastName('')).toBe('Enter your last name.')
  })

  it('cap the length at 100 characters', () => {
    expect(validateFirstName('a'.repeat(101))).toBe('Use 100 characters or fewer.')
    expect(validateLastName(` ${'a'.repeat(100)} `)).toBeNull()
  })
})

describe('validateRestaurantName', () => {
  it('requires a non-blank name', () => {
    expect(validateRestaurantName('   ')).toBe('Enter your restaurant name.')
  })

  it('caps the length at 255 characters', () => {
    expect(validateRestaurantName('a'.repeat(256))).toBe('Use 255 characters or fewer.')
    expect(validateRestaurantName('a'.repeat(255))).toBeNull()
  })
})

describe('validateNewPassword', () => {
  it.each([
    ['', 'Enter a password.'],
    ['Ab1!', 'Use at least 8 characters.'],
    [`Ab1!${'a'.repeat(125)}`, 'Use 128 characters or fewer.'],
    ['abcdefg1!', 'Add an uppercase letter.'],
    ['ABCDEFG1!', 'Add a lowercase letter.'],
    ['Abcdefgh!', 'Add a number.'],
    ['Abcdefgh1', 'Add a symbol, such as ! or #.'],
  ])('rejects %j', (password, message) => {
    expect(validateNewPassword(password)).toBe(message)
  })

  it('accepts a password that meets the backend policy', () => {
    expect(validateNewPassword('TestRestaurant1!')).toBeNull()
  })
})

describe('validateEula', () => {
  it('requires acceptance', () => {
    expect(validateEula(false)).not.toBeNull()
    expect(validateEula(true)).toBeNull()
  })
})

describe('passwordChecks', () => {
  const met = (password: string) =>
    passwordChecks(password)
      .filter((check) => check.met)
      .map((check) => check.label)

  it('ticks each rule the password already meets', () => {
    expect(met('')).toEqual([])
    expect(met('abcdefgh')).toEqual(['8+ characters'])
    expect(met('Abcdefg1')).toEqual(['8+ characters', 'Upper and lower case', 'A number'])
    expect(met('Str0ng!Password')).toEqual([
      '8+ characters',
      'Upper and lower case',
      'A number',
      'A symbol',
    ])
  })

  it('agrees with validateNewPassword', () => {
    for (const password of [
      'short',
      'alllowercase1!',
      'ALLUPPER1!',
      'NoNumber!',
      'NoSymbol1',
      'Str0ng!Password',
    ]) {
      const allMet = passwordChecks(password).every((check) => check.met)
      expect(allMet).toBe(validateNewPassword(password) === null)
    }
  })
})
