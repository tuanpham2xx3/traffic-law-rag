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
        <a href="/" className="home-brand" aria-label="Giao thông RAG - Trang chủ">
          <img src="/favicon.svg" alt="" />
          <span>
            <strong>Giao thông RAG</strong>
            <small>Hỏi đáp pháp lý có nguồn</small>
          </span>
        </a>
      </header>

      <main className="home-main">
        <section className="home-intro" aria-labelledby="home-title">
          <p className="eyebrow">Tra cứu pháp luật giao thông</p>
          <h1 id="home-title">Hỏi rõ quy định. Đọc kỹ nguồn.</h1>
          <p className="home-lede">
            Tra cứu mức phạt, hiệu lực văn bản và điều khoản liên quan trong một cuộc hội thoại có đối chiếu nguồn.
          </p>
          <div className="home-trust-list" aria-label="Nguyên tắc trả lời">
            <span><FileCheck2 size={18} /> Trích dẫn theo từng câu trả lời</span>
            <span><ShieldCheck size={18} /> Lịch sử được bảo vệ theo tài khoản</span>
          </div>
        </section>

        <section className="auth-surface" aria-labelledby="auth-surface-title">
          <p className="eyebrow">Bắt đầu</p>
          <h2 id="auth-surface-title">Đăng nhập bằng Google</h2>
          <p>Đăng nhập để vào chat, xem lại lịch sử và mở nguồn đã xác minh.</p>
          {authenticated ? (
            <p className="auth-note" aria-live="polite">Bạn đã đăng nhập.</p>
          ) : configured ? (
            <>
              {securityControl}
              <button
                type="button"
                className="send-button auth-google-button"
                disabled={googleDisabled}
                onClick={() => {
                  if (googleDisabled) return
                  setStatus('Đang chuyển đến Google...')
                  void onGoogleLogin().catch(() => setStatus('Không thể bắt đầu đăng nhập Google.'))
                }}
              >
                <LogIn size={17} />
                Đăng nhập bằng Google
              </button>
              {!securityReady ? (
                <p className="auth-note" role="status">Xác minh Cloudflare Turnstile trước khi đăng nhập Google.</p>
              ) : null}
            </>
          ) : (
            <p className="auth-note" role="alert">Chưa cấu hình đăng nhập. Thiếu cấu hình Supabase công khai.</p>
          )}
          <p className="auth-note" aria-live="polite">
            {status || 'Tài khoản Google được dùng để bảo vệ lịch sử hội thoại của bạn.'}
          </p>
          {showBack ? (
            <button type="button" className="inline-action home-back" onClick={onBackToHome}>
              Về trang chủ
            </button>
          ) : null}
        </section>
      </main>

      <footer className="home-footer">
        Thông tin chỉ để tham khảo. Luôn đối chiếu văn bản chính thức trước khi áp dụng.
      </footer>
    </div>
  )
}
