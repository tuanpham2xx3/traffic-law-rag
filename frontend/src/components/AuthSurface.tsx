import { useState } from 'react'
import { CalendarDays, FileCheck2, History, ShieldCheck } from 'lucide-react'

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
        <a href="/" className="home-brand" aria-label="Hỏi Đáp Giao Thông Đường Bộ - Trang chủ">
          <img
            src="/logo-48x48.png"
            srcSet="/logo-48x48.png 48w, /logo-512x512.png 512w"
            sizes="38px"
            alt=""
          />
          <span>
            <strong>Hỏi Đáp Giao Thông Đường Bộ</strong>
            <small>Hỏi đáp pháp lý có nguồn</small>
          </span>
        </a>
      </header>

      <main className="home-main">
        <section className="home-intro" aria-labelledby="home-title">
          <p className="eyebrow">Trợ lý pháp luật giao thông</p>
          <h1 id="home-title">Hỏi luật giao thông. Nhận câu trả lời có căn cứ.</h1>
          <p className="home-lede">
            Tra cứu mức phạt, quy định và căn cứ pháp lý từ văn bản chính thức qua hội thoại AI.
          </p>
          {configured && !authenticated ? (
            <>
              {securityControl}
              <div className="home-cta-row">
                <button
                  type="button"
                  className="send-button home-login-button google-login-button"
                  disabled={googleDisabled}
                  onClick={() => {
                    if (googleDisabled) return
                    setStatus('Đang chuyển đến Google...')
                    void onGoogleLogin().catch(() => setStatus('Không thể bắt đầu đăng nhập Google.'))
                  }}
                >
                  <GoogleLogo />
                  Đăng nhập với Google
                </button>
              </div>
              {!securityReady ? (
                <p className="auth-note" role="status">Xác minh Cloudflare Turnstile trước khi đăng nhập Google.</p>
              ) : null}
            </>
          ) : authenticated ? (
            <div className="home-cta-row">
              <a className="send-button home-login-button google-login-button" href="/chat">
                <GoogleLogo />
                Đăng nhập với Google
              </a>
            </div>
          ) : (
            <p className="auth-note" role="alert">Chưa cấu hình đăng nhập. Thiếu cấu hình Supabase công khai.</p>
          )}
          <div className="home-trust-list" aria-label="Nguyên tắc trả lời">
            <span data-trust="source"><FileCheck2 size={18} /> Dẫn nguồn văn bản chính thức</span>
            <span data-trust="security"><ShieldCheck size={18} /> Bảo mật cuộc trò chuyện</span>
            <span data-trust="history"><History size={18} /> Lưu lịch sử hỏi đáp</span>
          </div>
          {status ? <p className="auth-note" aria-live="polite">{status}</p> : null}
          {showBack ? (
            <button type="button" className="inline-action home-back" onClick={onBackToHome}>
              Về trang chủ
            </button>
          ) : null}
        </section>

        <section id="home-demo-preview" className="home-demo" aria-label="Ví dụ hỏi đáp có nguồn">
          <div className="demo-user-message">
            <span>Bạn</span>
            <p>Vượt đèn đỏ bằng xe máy bị phạt bao nhiêu?</p>
          </div>
          <div className="demo-answer">
            <span className="demo-speaker">Hỏi Đáp Giao Thông Đường Bộ</span>
            <p>
              Người điều khiển xe máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông có thể bị phạt:
            </p>
            <div className="demo-penalty">
              <span>Mức phạt tiền</span>
              <strong>4–6 triệu đồng</strong>
              <small>Có thể bị trừ 4 điểm giấy phép lái xe</small>
            </div>
            <div className="demo-source" aria-label="Nguồn văn bản chính thức">
              <span>
                <small>Nguồn văn bản chính thức</small>
                <strong>Nghị định 168/2024/NĐ-CP</strong>
                <small className="demo-source-provision">Theo điểm c khoản 7 Điều 7</small>
              </span>
              <FileCheck2 size={17} aria-hidden="true" />
            </div>
          </div>
          <div className="demo-meta">
            <span><CalendarDays size={15} /> Quy định có hiệu lực từ 01/01/2025</span>
          </div>
        </section>
      </main>

      <footer className="home-footer">
        Thông tin chỉ để tham khảo. Luôn đối chiếu văn bản chính thức và ngày hiệu lực trước khi áp dụng.
      </footer>
    </div>
  )
}

function GoogleLogo() {
  return (
    <svg className="google-logo" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path
        fill="#4285F4"
        d="M23.04 12.26c0-.82-.07-1.61-.21-2.36H12v4.46h6.19a5.29 5.29 0 0 1-2.29 3.47v2.88h3.71c2.17-2 3.43-4.94 3.43-8.45z"
      />
      <path
        fill="#34A853"
        d="M12 23.5c3.09 0 5.68-1.02 7.57-2.79l-3.71-2.88c-1.03.69-2.34 1.09-3.86 1.09-2.98 0-5.5-2.01-6.4-4.71H1.76v2.98A11.49 11.49 0 0 0 12 23.5z"
      />
      <path
        fill="#FBBC05"
        d="M5.6 14.21a6.9 6.9 0 0 1 0-4.42V6.81H1.76a11.49 11.49 0 0 0 0 10.38l3.84-2.98z"
      />
      <path
        fill="#EA4335"
        d="M12 5.08c1.68 0 3.19.58 4.38 1.71l3.27-3.27A10.98 10.98 0 0 0 12 .5 11.49 11.49 0 0 0 1.76 6.81L5.6 9.79c.9-2.7 3.42-4.71 6.4-4.71z"
      />
    </svg>
  )
}
