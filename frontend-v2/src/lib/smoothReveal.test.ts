import { describe, expect, it } from 'vitest'
import { buildRevealChunks, revealDelayMs } from './smoothReveal'

describe('smoothReveal', () => {
  it('preserves Vietnamese text exactly while splitting it into readable chunks', () => {
    const text = 'Theo quy định hiện hành, người lái xe phải chấp hành tín hiệu. Mức phạt tùy hành vi.'
    const chunks = buildRevealChunks(text)

    expect(chunks.length).toBeGreaterThan(2)
    expect(chunks.join('')).toBe(text)
  })

  it('uses higher throughput when the reveal backlog is long', () => {
    expect(revealDelayMs('nội dung ', 121)).toBeLessThan(revealDelayMs('nội dung ', 10))
  })

  it('keeps empty answers empty', () => {
    expect(buildRevealChunks('')).toEqual([])
  })
})
