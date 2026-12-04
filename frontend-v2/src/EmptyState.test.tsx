import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { EmptyState } from './components/EmptyState'

afterEach(() => {
  cleanup()
})

describe('EmptyState', () => {
  it('renders a compact chat-first empty state with sample questions', async () => {
    const user = userEvent.setup()
    const onPick = vi.fn()

    render(<EmptyState onPick={onPick} />)

    expect(screen.getByRole('heading', { name: 'Bạn cần tra cứu quy định nào?' })).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?' }))
    expect(onPick).toHaveBeenCalledWith('Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?')
  })
})
