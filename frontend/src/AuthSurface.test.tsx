import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AuthSurface } from './components/AuthSurface'

afterEach(() => {
  cleanup()
})

describe('AuthSurface', () => {
  it('exposes a start-chat CTA when the security session is ready', async () => {
    const user = userEvent.setup()
    const onStartChat = vi.fn()

    render(
      <AuthSurface
        configured={false}
        authenticated={false}
        securityReady={true}
        onStartChat={onStartChat}
        onGoogleLogin={vi.fn()}
        onBackToHome={vi.fn()}
      />,
    )

    await user.click(screen.getByRole('button', { name: 'Bắt đầu chat' }))

    expect(onStartChat).toHaveBeenCalledTimes(1)
  })

  it('renders one Google login action and no credential fields', async () => {
    const user = userEvent.setup()
    const onGoogleLogin = vi.fn().mockResolvedValue(undefined)

    render(
      <AuthSurface
        configured={true}
        authenticated={false}
        securityReady={true}
        onGoogleLogin={onGoogleLogin}
        onBackToHome={vi.fn()}
      />,
    )

    await user.click(screen.getByRole('button', { name: 'Đăng nhập với Google' }))

    expect(onGoogleLogin).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('textbox', { name: /email|password|phone/i })).toBeNull()
    expect(document.querySelector('input[type="email"]')).toBeNull()
    expect(document.querySelector('input[type="password"]')).toBeNull()
    expect(screen.queryByText(/magic|anonymous|phone|password/i)).toBeNull()
  })

  it('blocks Google login until the security session is ready', async () => {
    const user = userEvent.setup()
    const onGoogleLogin = vi.fn().mockResolvedValue(undefined)

    render(
      <AuthSurface
        configured={true}
        authenticated={false}
        securityReady={false}
        onGoogleLogin={onGoogleLogin}
        onBackToHome={vi.fn()}
      />,
    )

    const googleButton = screen.getByRole('button', { name: 'Đăng nhập với Google' })
    expect((googleButton as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByRole('status').textContent).toContain('Phiên bảo mật chưa sẵn sàng')

    await user.click(googleButton)

    expect(onGoogleLogin).not.toHaveBeenCalled()
  })

  it('fails closed when auth config is missing', () => {
    render(
      <AuthSurface
        configured={false}
        authenticated={false}
        securityReady={false}
        onGoogleLogin={vi.fn()}
        onBackToHome={vi.fn()}
      />,
    )

    expect(screen.getByRole('alert').textContent).toContain('Chưa cấu hình đăng nhập')
    expect(screen.queryByRole('button', { name: 'Đăng nhập với Google' })).toBeNull()
  })

  it('keeps the primary CTA visible after login without status filler copy', () => {
    render(
      <AuthSurface
        configured={true}
        authenticated={true}
        securityReady={true}
        onGoogleLogin={vi.fn()}
        onBackToHome={vi.fn()}
      />,
    )

    expect(screen.getByRole('link', { name: 'Bắt đầu chat' }).getAttribute('href')).toBe('/chat')
    expect(screen.queryByText('Bạn đã đăng nhập.')).toBeNull()
    expect(screen.queryByText('Đăng nhập bằng Google để vào chat và lưu lịch sử hội thoại.')).toBeNull()
  })

  it('shows the demo legal source provision under the document name', () => {
    render(
      <AuthSurface
        configured={true}
        authenticated={false}
        securityReady={true}
        onGoogleLogin={vi.fn()}
        onBackToHome={vi.fn()}
      />,
    )

    expect(screen.getByText('Nghị định 168/2024/NĐ-CP')).toBeTruthy()
    expect(screen.getByText('Theo điểm c khoản 7 Điều 7')).toBeTruthy()
  })
})
