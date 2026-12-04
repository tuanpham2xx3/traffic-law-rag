import { describe, expect, it } from 'vitest'
import { citationDisplay, formatLegalDate } from './citationDisplay'

describe('citation display', () => {
  it('formats a legal date without local timezone conversion', () => {
    expect(formatLegalDate('2025-01-01')).toBe('01/01/2025')
    expect(formatLegalDate('2025-02-29')).toBeNull()
    expect(formatLegalDate('2025-01-01T00:00:00Z')).toBeNull()
  })

  it('prefers canonical response metadata over citation-id parsing', () => {
    expect(citationDisplay({
      id: 'ND-168-2024::dieu_6::0001',
      title: 'Tên văn bản chuẩn từ API',
      provision: 'Điều 6 khoản 5',
    })).toMatchObject({
      title: 'Tên văn bản chuẩn từ API',
      provision: 'Điều 6 khoản 5',
    })
  })

  it('uses citation-id parsing only when public metadata is unavailable', () => {
    expect(citationDisplay({ id: 'ND-168-2024::dieu_6::0001' })).toMatchObject({
      title: 'Nghị định 168/2024/NĐ-CP',
      provision: 'Điều 6',
    })
  })
})
