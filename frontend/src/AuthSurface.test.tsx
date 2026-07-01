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
        onGoogleLogin={onGoogleLogin}
        onBackToHome={vi.fn()}
      />,
    )

    await user.click(screen.getByRole('button', { name: 'Dang nhap bang Google' }))

    expect(onGoogleLogin).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('textbox', { name: /email|password|phone/i })).toBeNull()
    expect(document.querySelector('input[type="email"]')).toBeNull()
    expect(document.querySelector('input[type="password"]')).toBeNull()
    expect(screen.queryByText(/magic|anonymous|phone|password/i)).toBeNull()
  })

  it('fails closed when auth config is missing', () => {
    render(
      <AuthSurface
        configured={false}
        authenticated={false}
        onGoogleLogin={vi.fn()}
        onBackToHome={vi.fn()}
      />,
    )

    expect(screen.getByRole('alert').textContent).toContain('Auth chua cau hinh')
    expect(screen.queryByRole('button', { name: 'Dang nhap bang Google' })).toBeNull()
  })
})
