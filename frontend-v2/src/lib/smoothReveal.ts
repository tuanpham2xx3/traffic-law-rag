const SENTENCE_END = /[.!?;:…][”’"')\]]?\s*$/u

export function buildRevealChunks(text: string): string[] {
  if (!text) return []

  const segments = segmentWords(text)
  const wordCount = segments.filter((segment) => /[\p{L}\p{N}]/u.test(segment)).length
  const wordsPerChunk = wordCount > 240 ? 4 : wordCount > 100 ? 3 : 2
  const chunks: string[] = []
  let current = ''
  let words = 0

  for (const segment of segments) {
    current += segment
    if (/[\p{L}\p{N}]/u.test(segment)) words += 1
    const sentenceBoundary = SENTENCE_END.test(current)
    if (words >= wordsPerChunk || sentenceBoundary) {
      chunks.push(current)
      current = ''
      words = 0
    }
  }
  if (current) chunks.push(current)
  return chunks
}

export function revealDelayMs(chunk: string, remainingChunks: number): number {
  if (remainingChunks > 120) return 8
  if (remainingChunks > 60) return 14
  return SENTENCE_END.test(chunk) ? 64 : 24
}

function segmentWords(text: string): string[] {
  if (typeof Intl.Segmenter === 'function') {
    const segmenter = new Intl.Segmenter('vi', { granularity: 'word' })
    return Array.from(segmenter.segment(text), ({ segment }) => segment)
  }
  return text.match(/\s+|[^\s]+/gu) ?? [text]
}
