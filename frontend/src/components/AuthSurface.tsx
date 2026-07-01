import { useState } from 'react'

export function AuthSurface({
  configured,
  authenticated,
  onGoogleLogin,
  onBackToChat,
}: {
  configured: boolean
  authenticated: boolean
  onGoogleLogin: () => Promise<void>
  onBackToChat: () => void
}) {
  const [status, setStatus] = useState('')

  return (
    <section className="auth-surface" aria-labelledby="auth-surface-title">
      <p className="eyebrow">Tai khoan va lich su</p>
      <h2 id="auth-surface-title">Dang nhap bang Google de xem lich su server</h2>
      <p>
        Chat cong khai van dung duoc trong phien hien tai. Dang nhap chi mo lich su hoi thoai theo tai khoan.
      </p>
      {authenticated ? (
        <p className="auth-note" aria-live="polite">Ban da dang nhap.</p>
      ) : configured ? (
        <button
          type="button"
          className="send-button auth-google-button"
          onClick={() => {
            setStatus('Dang chuyen den Google...')
            void onGoogleLogin().catch(() => setStatus('Khong the bat dau dang nhap Google.'))
          }}
        >
          Dang nhap bang Google
        </button>
      ) : (
        <p className="auth-note" role="alert">Auth chua cau hinh. Thieu Supabase public config.</p>
      )}
      <p className="auth-note" aria-live="polite">
        {status || 'Backend chi nhan Supabase Bearer access token, khong nhan Google token truc tiep.'}
      </p>
      <button type="button" className="inline-action" onClick={onBackToChat}>
        Quay lai chat
      </button>
    </section>
  )
}
