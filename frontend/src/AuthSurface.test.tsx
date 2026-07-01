import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AuthSurface } from './components/AuthSurface'

afterEach(() => {
  cleanup()
})

describe('AuthSurface', () => {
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

    await user.click(screen.getByRole('button', { name: 'Đăng nhập bằng Google' }))

    expect(onGoogleLogin).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('textbox', { name: /email|password|phone/i })).toBeNull()
    expect(document.querySelector('input[type="email"]')).toBeNull()
    expect(document.querySelector('input[type="password"]')).toBeNull()
    expect(screen.queryByText(/magic|anonymous|phone|password/i)).toBeNull()
  })

  it('blocks Google login until Turnstile-backed session is ready', async () => {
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

    const googleButton = screen.getByRole('button', { name: 'Đăng nhập bằng Google' })
    expect((googleButton as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByRole('status').textContent).toContain('Cloudflare Turnstile')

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
    expect(screen.queryByRole('button', { name: 'Đăng nhập bằng Google' })).toBeNull()
  })
})
