import { useState } from 'react'
import { FileCheck2, LogIn, ShieldCheck } from 'lucide-react'

export function AuthSurface({
  configured,
  authenticated,
  securityReady,
  securityControl,
  showBack = false,
  onGoogleLogin,
  onBackToHome,
}: {
  configured: boolean
  authenticated: boolean
  securityReady: boolean
  securityControl?: React.ReactNode
  showBack?: boolean
  onGoogleLogin: () => Promise<void>
  onBackToHome: () => void
}) {
  const [status, setStatus] = useState('')
  const googleDisabled = !securityReady

  return (
    <div className="home-page">
      <header className="home-header">
        <a href="/" className="home-brand" aria-label="Giao thong RAG - Trang chu">
          <img src="/favicon.svg" alt="" />
          <span>
            <strong>Giao thong RAG</strong>
            <small>Hoi dap phap ly co nguon</small>
          </span>
        </a>
      </header>

      <main className="home-main">
        <section className="home-intro" aria-labelledby="home-title">
          <p className="eyebrow">Tra cuu phap luat giao thong</p>
          <h1 id="home-title">Hoi ro quy dinh. Doc ky nguon.</h1>
          <p className="home-lede">
            Tra cuu muc phat, hieu luc van ban va dieu khoan lien quan trong mot cuoc hoi thoai co doi chieu nguon.
          </p>
          <div className="home-trust-list" aria-label="Nguyen tac tra loi">
            <span><FileCheck2 size={18} /> Trich dan theo tung cau tra loi</span>
            <span><ShieldCheck size={18} /> Lich su duoc bao ve theo tai khoan</span>
          </div>
        </section>

        <section className="auth-surface" aria-labelledby="auth-surface-title">
          <p className="eyebrow">Bat dau</p>
          <h2 id="auth-surface-title">Dang nhap bang Google</h2>
          <p>Dang nhap de vao chat, xem lai lich su va mo nguon da xac minh.</p>
          {authenticated ? (
            <p className="auth-note" aria-live="polite">Ban da dang nhap.</p>
          ) : configured ? (
            <>
              {securityControl}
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
                <LogIn size={17} />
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
            {status || 'Tai khoan Google duoc dung de bao ve lich su hoi thoai cua ban.'}
          </p>
          {showBack ? (
            <button type="button" className="inline-action home-back" onClick={onBackToHome}>
              Ve trang chu
            </button>
          ) : null}
        </section>
      </main>

      <footer className="home-footer">
        Thong tin chi de tham khao. Luon doi chieu van ban chinh thuc truoc khi ap dung.
      </footer>
    </div>
  )
}
