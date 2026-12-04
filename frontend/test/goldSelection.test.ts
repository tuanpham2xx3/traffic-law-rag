import { describe, expect, it } from 'vitest'

import { selectRequestedGoldCases } from '../e2e/support/goldSelection'

type GoldCase = { id: string; question: string }

const fixture: GoldCase[] = [
  { id: 'case-a', question: 'A' },
  { id: 'case-b', question: 'B' },
]

describe('live Gold case selection', () => {
  it('returns the full fixture when no case ids were requested', () => {
    expect(selectRequestedGoldCases(fixture, new Set())).toEqual(fixture)
  })

  it('preserves fixture order for requested cases', () => {
    expect(selectRequestedGoldCases(fixture, new Set(['case-b', 'case-a']))).toEqual(fixture)
  })

  it('fails when any explicitly requested case is absent from the fixture', () => {
    expect(() => selectRequestedGoldCases(fixture, new Set(['case-a', 'case-missing'])))
      .toThrow('PENTEST_CASE_IDS missing from fixture: case-missing')
  })

  it('fails clearly when the fixture is empty', () => {
    expect(() => selectRequestedGoldCases([], new Set()))
      .toThrow('Gold fixture contains no cases')
  })
})
