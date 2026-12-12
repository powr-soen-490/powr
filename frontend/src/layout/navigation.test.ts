// Source-File AI Declaration
// AI contribution: 50% or more AI-generated

import { describe, expect, it } from 'vitest'
import { getVisibleNavigation, PAGE_FLAGS } from './navigation'

describe('getVisibleNavigation', () => {
  it('only includes pages with enabled flags', () => {
    const navigation = getVisibleNavigation((flag) => flag !== PAGE_FLAGS.inventory)

    expect(navigation.map(({ id }) => id)).not.toContain('inventory')
    expect(navigation.map(({ id }) => id)).toContain('team')
    expect(navigation).toHaveLength(7)
    expect(navigation.map(({ id }) => id)).toContain('accessRequests')
  })

  it('shows Team when Settings is enabled because they share the rollout flag', () => {
    const navigation = getVisibleNavigation((flag) => flag === PAGE_FLAGS.settings)

    expect(navigation.map(({ id }) => id)).toEqual(['team', 'settings', 'accessRequests'])
    expect(PAGE_FLAGS.team).toBe(PAGE_FLAGS.settings)
  })

  it('keeps the admin page independent from restaurant page flags', () => {
    expect(getVisibleNavigation(() => false).map(({ id }) => id)).toEqual(['accessRequests'])
  })
})
