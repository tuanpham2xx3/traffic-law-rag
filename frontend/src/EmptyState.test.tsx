import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { EmptyState } from './components/EmptyState'

afterEach(() => {
  cleanup()
})

describe('EmptyState', () => {
  it('renders 6 curated v1.1 sample question cards and forwards clicked question text', async () => {
    const user = userEvent.setup()
    const onPick = vi.fn()

    render(<EmptyState onPick={onPick} />)

    expect(screen.getByRole('heading', { name: 'Bạn cần tra cứu quy định nào?' })).toBeTruthy()
    const expectedSamples = [
      'Xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông bị phạt tiền bao nhiêu và bị trừ bao nhiêu điểm giấy phép lái xe?',
      'Theo Nghị định 168/2024/NĐ-CP, ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt tiền bao nhiêu?',
      'GPLX hạng A1 cấp trước ngày Luật mới có hiệu lực, nếu chưa đổi thì được tiếp tục lái loại xe nào?',
      'Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?',
      'Vượt đèn đỏ xe máy bị phạt bao nhiêu tiền và bị trừ mấy điểm giấy phép lái xe?',
      'Vì sao xe mô tô, xe gắn máy không kiểm định toàn bộ an toàn kỹ thuật như ô tô và chứng nhận kiểm định khí thải được cấp dưới dạng nào?',
    ]
    for (const sample of expectedSamples) {
      expect(screen.getByRole('button', { name: sample })).toBeTruthy()
    }

    await user.click(screen.getByRole('button', { name: 'Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?' }))
    expect(onPick).toHaveBeenCalledWith('Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?')
  })
})
