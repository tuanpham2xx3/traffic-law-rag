import { ArrowRight, CalendarDays, FileCheck2, History, ShieldCheck } from 'lucide-react'
import type { PolicySection } from '../lib/routes'
import { LegalFooterBar } from './LegalPolicyView'

export function AuthSurface({
  securityReady,
  securityControl,
  onStartChat,
  onOpenPolicy,
}: {
  securityReady: boolean
  securityControl?: React.ReactNode
  onStartChat?: () => void
  onOpenPolicy?: (section: PolicySection) => void
}) {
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
          {securityControl}
          <div className="home-cta-row">
            <button
              type="button"
              className="send-button home-start-button"
              disabled={startDisabled}
              onClick={() => onStartChat?.()}
            >
              <ArrowRight size={22} aria-hidden="true" />
              Bắt đầu chat
            </button>
          </div>
          {!securityReady ? (
            <p className="auth-note" role="status">Đang chuẩn bị phiên chat. Vui lòng đợi ít giây.</p>
          ) : null}
          <div className="home-trust-list" aria-label="Nguyên tắc trả lời">
            <span data-trust="source"><FileCheck2 size={18} /> Dẫn nguồn văn bản chính thức</span>
            <span data-trust="security"><ShieldCheck size={18} /> Bảo mật cuộc trò chuyện</span>
            <span data-trust="history"><History size={18} /> Lưu lịch sử hỏi đáp</span>
          </div>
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
        <LegalFooterBar onOpenPolicy={onOpenPolicy} className="home-legal-footer" />
      </footer>
    </div>
  )
}
