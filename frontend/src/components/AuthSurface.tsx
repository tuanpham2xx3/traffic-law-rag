import { useState } from 'react'
import { ArrowRight, CalendarDays, FileCheck2, History, ShieldCheck } from 'lucide-react'

export function AuthSurface({
  configured,
  authenticated,
  securityReady,
  securityControl,
  showBack = false,
  onStartChat,
  onGoogleLogin,
  onBackToHome,
}: {
  configured: boolean
  authenticated: boolean
  securityReady: boolean
  securityControl?: React.ReactNode
  showBack?: boolean
  onStartChat?: () => void
  onGoogleLogin: () => Promise<void>
  onBackToHome: () => void
}) {
  const [status, setStatus] = useState('')
  const googleDisabled = !securityReady
  const startDisabled = !securityReady || !onStartChat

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
            <small>Trợ lý pháp luật giao thông</small>
          </span>
        </a>
      </header>

      <main className="home-main">
        <section className="home-intro" aria-labelledby="home-title">
          <h1 id="home-title">Hỏi luật giao thông. Nhận câu trả lời có căn cứ.</h1>
          <p className="home-lede">
            Tra cứu mức phạt, quy định và căn cứ pháp lý từ văn bản chính thức qua hội thoại AI.
          </p>
          {!authenticated ? (
            <>
              {securityControl}
              <div className="home-cta-row">
                <button
                  type="button"
                  className="send-button home-login-button home-start-button"
                  disabled={startDisabled}
                  onClick={() => onStartChat?.()}
                >
                  <ArrowRight size={22} aria-hidden="true" />
                  Bắt đầu chat
                </button>
              </div>
              {configured ? (
                <button
                  type="button"
                  className="inline-action home-google-secondary"
                  disabled={googleDisabled}
                  onClick={() => {
                    if (googleDisabled) return
                    setStatus('Đang chuyển đến Google...')
                    void onGoogleLogin().catch(() => setStatus('Không thể bắt đầu đăng nhập Google.'))
                  }}
                >
                  <span aria-label="Đăng nhập với Google">Đăng nhập với Google để lưu lịch sử</span>
                </button>
              ) : null}
              {!securityReady ? (
                <p className="auth-note" role="status">Xác minh Cloudflare Turnstile trước khi bắt đầu chat hoặc đăng nhập Google.</p>
              ) : null}
              {!configured ? (
                <p className="auth-note" role="alert">Chưa cấu hình đăng nhập. Thiếu cấu hình Supabase công khai; bạn vẫn có thể bắt đầu chat.</p>
              ) : null}
            </>
          ) : (
            <div className="home-cta-row">
              <a className="send-button home-login-button google-login-button" href="/chat">
                <ArrowRight size={22} aria-hidden="true" />
                Bắt đầu chat
              </a>
            </div>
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
