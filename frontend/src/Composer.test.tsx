import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Composer } from './components/Composer'

afterEach(() => {
  cleanup()
})

describe('Composer', () => {
  it('submits with Enter and leaves Shift+Enter for multiline text', async () => {
    const user = userEvent.setup()
    const onChange = vi.fn()
    const onSubmit = vi.fn()

    render(
      <Composer
        value="Cau hoi"
        ready={true}
        isSending={false}
        canSend={true}
        onChange={onChange}
        onSubmit={onSubmit}
        onStop={vi.fn()}
      />,
    )

    const input = screen.getByLabelText('Nhập câu hỏi')
    await user.click(input)
    await user.keyboard('{Shift>}{Enter}{/Shift}')
    expect(onSubmit).not.toHaveBeenCalled()

    await user.keyboard('{Enter}')
    expect(onSubmit).toHaveBeenCalledTimes(1)
  })

  it('disables input and submit when the session is not ready', () => {
    render(
      <Composer
        value="Cau hoi"
        ready={false}
        isSending={false}
        canSend={false}
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        onStop={vi.fn()}
      />,
    )

    expect(screen.getByLabelText('Nhập câu hỏi')).toHaveProperty('disabled', true)
    expect(screen.getByRole('button', { name: /gửi/i })).toHaveProperty('disabled', true)
  })

  it('does not submit with Enter while conversation bootstrap is incomplete', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn()

    render(
      <Composer
        value="Cau hoi"
        ready={true}
        isSending={false}
        canSend={false}
        onChange={vi.fn()}
        onSubmit={onSubmit}
        onStop={vi.fn()}
      />,
    )

    const input = screen.getByRole('textbox')
    expect(input).toHaveProperty('disabled', false)
    await user.click(input)
    await user.keyboard('{Enter}')

    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('shows the stop action while a request is streaming', async () => {
    const user = userEvent.setup()
    const onStop = vi.fn()

    render(
      <Composer
        value=""
        ready={true}
        isSending={true}
        canSend={false}
        onChange={vi.fn()}
        onSubmit={vi.fn()}
        onStop={onStop}
      />,
    )

    await user.click(screen.getByRole('button', { name: /dừng/i }))
    expect(onStop).toHaveBeenCalledTimes(1)
  })
})
