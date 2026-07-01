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

    expect(screen.getByRole('heading', { name: 'Hoi mot cau, xem nguon truoc khi tin.' })).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Xe may khong doi mu bao hiem bi xu phat the nao?' }))
    expect(onPick).toHaveBeenCalledWith('Xe may khong doi mu bao hiem bi xu phat the nao?')
  })
})
