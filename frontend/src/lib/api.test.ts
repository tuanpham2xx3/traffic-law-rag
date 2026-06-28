import { describe, expect, it } from 'vitest'
import { normalizeCitations } from './api'

describe('normalizeCitations', () => {
  it('maps string citations into inspectable source records', () => {
    const citations = normalizeCitations({
      citations: ['chunk-1'],
      source_verdict: 'passed',
    })

    expect(citations[0]).toMatchObject({
      id: 'chunk-1',
      provision: 'chunk-1',
      verifierStatus: 'passed',
    })
  })
})
