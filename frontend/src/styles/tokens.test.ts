// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import css from './tokens.css?raw'

// Reads one block of custom properties, e.g. ":root {" or ":root[data-theme='dark'] {".
function block(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`)
  const body = css.slice(start, css.indexOf('}', start))
  const tokens: Record<string, string> = {}
  for (const [, name, value] of body.matchAll(/(--[\w-]+):\s*([^;]+);/g))
    tokens[name] = value.trim()
  return tokens
}

const LIGHT = block(':root')
const DARK = { ...LIGHT, ...block(":root[data-theme='dark']") }

function resolve(tokens: Record<string, string>, name: string): string {
  const value = tokens[name]
  const ref = /^var\((--[\w-]+)\)$/.exec(value)
  return ref ? resolve(tokens, ref[1]) : value
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(tokens: Record<string, string>, text: string, background: string): number {
  const [a, b] = [luminance(resolve(tokens, text)), luminance(resolve(tokens, background))]
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
}

// Text colour, background, and where the pair shows up. All are body-size text, so 4.5:1.
const PAIRS: [text: string, background: string][] = [
  ['--color-text', '--color-bg'],
  ['--color-text', '--color-surface'],
  ['--color-text', '--color-accent-bg'],
  ['--color-text', '--color-primary-light'],
  ['--color-text-secondary', '--color-surface'],
  ['--color-text-secondary', '--color-neutral-bg'],
  ['--color-text-secondary', '--color-primary-subtle'],
  ['--color-text-muted', '--color-bg'],
  ['--color-text-muted', '--color-surface'],
  ['--color-text-muted', '--color-neutral-bg'],
  ['--color-text-muted', '--color-accent-bg'],
  ['--color-text-muted', '--color-divider'],
  ['--color-primary', '--color-surface'],
  ['--color-primary', '--color-primary-light'],
  ['--color-primary-dark', '--color-primary-light'],
  ['--color-on-fill', '--color-primary'],
  ['--color-on-fill', '--color-primary-dark'],
  ['--color-on-fill', '--color-error'],
  ['--color-on-fill', '--color-success'],
  ['--color-success', '--color-surface'],
  ['--color-success', '--color-success-bg'],
  ['--color-success', '--color-accent-bg'],
  ['--color-warning', '--color-bg'],
  ['--color-warning', '--color-surface'],
  ['--color-warning', '--color-warning-bg'],
  ['--color-warning', '--color-accent-bg'],
  ['--color-error', '--color-surface'],
  ['--color-error', '--color-error-bg'],
  ['--color-error', '--color-accent-bg'],
  ['--color-sidebar-text', '--color-sidebar'],
  ['--color-sidebar-text', '--color-sidebar-active'],
  ['--color-sidebar-strong', '--color-sidebar'],
  ['--color-sidebar-muted', '--color-sidebar'],
  ['--color-primary', '--color-sidebar-active'],
  ['--color-on-inverse', '--color-inverse'],
  ['--color-mint', '--color-inverse'],
  ['--color-text-muted', '--color-primary-subtle'],
]

describe.each([
  ['light', LIGHT],
  ['dark', DARK],
])('%s theme colours', (_, tokens) => {
  it.each(PAIRS)('%s on %s meets WCAG AA (4.5:1)', (text, background) => {
    expect(contrast(tokens, text, background)).toBeGreaterThanOrEqual(4.5)
  })
})
