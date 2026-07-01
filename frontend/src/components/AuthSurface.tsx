import { useState } from 'react'

export function AuthSurface({
  configured,
  authenticated,
  securityReady,
  onGoogleLogin,
  onBackToHome,
}: {
  configured: boolean
  authenticated: boolean
  securityReady: boolean
  onGoogleLogin: () => Promise<void>
  onBackToHome: () => void
}) {
  const [status, setStatus] = useState('')
  const googleDisabled = !securityReady

  return (
    <section className="auth-surface" aria-labelledby="auth-surface-title">
      <p className="eyebrow">Tai khoan va lich su</p>
      <h2 id="auth-surface-title">Dang nhap bang Google de xem lich su server</h2>
      <p>
        Dang nhap la bat buoc de vao chat, tai lich su hoi thoai va xem nguon da xac minh theo tai khoan.
      </p>
      {authenticated ? (
        <p className="auth-note" aria-live="polite">Ban da dang nhap.</p>
      ) : configured ? (
        <>
          <button
            type="button"
            className="send-button auth-google-button"
            disabled={googleDisabled}
            onClick={() => {
              if (googleDisabled) return
              setStatus('Dang chuyen den Google...')
              void onGoogleLogin().catch(() => setStatus('Khong the bat dau dang nhap Google.'))
            }}
          >
            Dang nhap bang Google
          </button>
          {!securityReady ? (
            <p className="auth-note" role="status">Xac minh Cloudflare Turnstile truoc khi dang nhap Google.</p>
          ) : null}
        </>
      ) : (
        <p className="auth-note" role="alert">Auth chua cau hinh. Thieu Supabase public config.</p>
      )}
      <p className="auth-note" aria-live="polite">
        {status || 'Backend chi nhan Supabase Bearer access token, khong nhan Google token truc tiep.'}
      </p>
      <button type="button" className="inline-action" onClick={onBackToHome}>
        Ve trang chu
      </button>
    </section>
  )
}
