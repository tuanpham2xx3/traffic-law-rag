import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AuthSurface } from './components/AuthSurface'

afterEach(cleanup)

describe('AuthSurface guest demo', () => {
  it('starts guest chat without exposing account controls', () => {
    const onStartChat = vi.fn()
    render(<AuthSurface securityReady onStartChat={onStartChat} />)

    fireEvent.click(screen.getByRole('button', { name: 'Bắt đầu chat' }))

    expect(onStartChat).toHaveBeenCalledTimes(1)
    expect(screen.queryByText(/đăng nhập/i)).toBeNull()
    expect(screen.queryByText(/Google/i)).toBeNull()
    expect(screen.queryByText(/nâng cấp/i)).toBeNull()
  })

  it('waits for the guest security session before starting chat', () => {
    const onStartChat = vi.fn()
    render(<AuthSurface securityReady={false} onStartChat={onStartChat} />)

    const start = screen.getByRole('button', { name: 'Bắt đầu chat' })
    expect(start.getAttribute('disabled')).not.toBeNull()
    expect(screen.getByRole('status').textContent).toContain('Đang chuẩn bị phiên chat')
  })

  it('renders the supplied security control', () => {
    render(
      <AuthSurface
        securityReady
        securityControl={<div data-testid="security-control">ready</div>}
        onStartChat={() => undefined}
      />,
    )

    expect(screen.getByTestId('security-control').textContent).toBe('ready')
  })
})
