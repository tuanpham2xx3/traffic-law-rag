import * as Dialog from '@radix-ui/react-dialog'
import { ArrowLeft, FileText, Lock, Scale, ShieldAlert, X } from 'lucide-react'
import { policyPath, type PolicySection } from '../lib/routes'

type LegalSectionCopy = {
  id: PolicySection
  label: string
  title: string
  subtitle: string
  bullets: readonly { heading: string; detail: string }[]
}

const LEGAL_SECTIONS: readonly LegalSectionCopy[] = [
  {
    id: 'disclaimer',
    label: 'Miễn trừ pháp lý',
    title: 'Tuyên bố miễn trừ trách nhiệm pháp lý',
    subtitle:
      'Thông tin chỉ để tham khảo. Luôn đối chiếu văn bản chính thức và ngày hiệu lực trước khi áp dụng.',
    bullets: [
      {
        heading: 'Phạm vi ngữ liệu & hiệu lực văn bản',
        detail:
          'Hệ thống tra cứu và trích dẫn từ Luật Trật tự, an toàn giao thông đường bộ 36/2024/QH15, Nghị định 168/2024/NĐ-CP, Thông tư 47/2024/TT-BGTVT cùng các văn bản liên quan có hiệu lực từ ngày 01/01/2025.',
      },
      {
        heading: 'Không thay thế tư vấn pháp lý chính thức',
        detail:
          'Câu trả lời do hệ thống RAG kết hợp bộ kiểm chứng trích dẫn (Source Verifier) tổng hợp tự động nhằm hỗ trợ tra cứu nhanh; không thay thế văn bản áp dụng pháp luật, ý kiến luật sư hoặc quyết định xử phạt của cơ quan có thẩm quyền.',
      },
      {
        heading: 'Nguyên tắc an toàn Fail-closed & làm rõ',
        detail:
          'Khi câu hỏi thiếu dữ kiện định danh hành vi (loại phương tiện, ngưỡng tốc độ, mức nồng độ cồn) hoặc không đủ căn cứ điều khoản trong ngữ liệu đã xác minh, hệ thống sẽ chủ động hỏi làm rõ hoặc từ chối trả lời thay vì suy đoán.',
      },
    ],
  },
  {
    id: 'privacy',
    label: 'Chính sách bảo mật',
    title: 'Chính sách bảo mật & xử lý dữ liệu',
    subtitle:
      'Tuân thủ nguyên tắc tối thiểu dữ liệu theo Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân.',
    bullets: [
      {
        heading: 'Không nhập thông tin định danh cá nhân (PII)',
        detail:
          'Vui lòng không cung cấp số CCCD/CMND, biển số xe, số giấy phép lái xe, số điện thoại, địa chỉ cư trú hoặc họ tên cá nhân trong nội dung câu hỏi.',
      },
      {
        heading: 'Bảo mật phiên & truyền tải',
        detail:
          'Phiên làm việc sử dụng cookie bảo mật gắn cờ __Host-, HttpOnly, Secure, SameSite=Lax kèm cơ chế kiểm tra CSRF Token và Origin cho các yêu cầu API.',
      },
      {
        heading: 'Lưu trữ lịch sử & đo lường ẩn danh',
        detail:
          'Ở chế độ phiên khách không bật lưu trữ máy chủ, lịch sử hỏi đáp chỉ tồn tại tạm thời trên phiên trình duyệt hiện tại. Nếu kích hoạt đo lường ẩn danh, hệ thống chỉ ghi nhận sự kiện thao tác giao diện (không gửi nội dung chat hay định danh người dùng).',
      },
    ],
  },
  {
    id: 'terms',
    label: 'Điều khoản sử dụng',
    title: 'Điều khoản sử dụng dịch vụ',
    subtitle:
      'Quy định về sử dụng hợp pháp, giới hạn truy cập công bằng và kiểm chứng nguồn trước khi áp dụng.',
    bullets: [
      {
        heading: 'Mục đích sử dụng hợp pháp',
        detail:
          'Dịch vụ phục vụ tra cứu và đối chiếu quy định pháp luật giao thông đường bộ Việt Nam. Nghiêm cấm sử dụng kết quả đầu ra để giả mạo văn bản cơ quan nhà nước hoặc xuyên tạc nội dung điều khoản.',
      },
      {
        heading: 'Giới hạn truy cập công bằng (Fair-use) & an ninh',
        detail:
          'Hệ thống áp dụng kiểm soát tần suất theo phiên và hạn mức ngày để duy trì chất lượng phục vụ ổn định. Nghiêm cấm hành vi gửi yêu cầu tự động quá tải, can thiệp chỉ thị hệ thống (prompt injection) hoặc vượt cơ chế bảo vệ.',
      },
      {
        heading: 'Trách nhiệm đối chiếu hiệu lực hiện hành',
        detail:
          'Quy định xử phạt, điểm giấy phép lái xe và điều khoản chuyển tiếp có thể được sửa đổi, bổ sung theo thời gian; người sử dụng cần mở phần Nguồn và trích dẫn để kiểm tra điều khoản gốc trước khi áp dụng thực tế.',
      },
    ],
  },
]

function sectionIcon(section: PolicySection) {
  if (section === 'disclaimer') return <Scale size={16} aria-hidden="true" />
  if (section === 'privacy') return <Lock size={16} aria-hidden="true" />
  return <FileText size={16} aria-hidden="true" />
}

function getSection(section: PolicySection): LegalSectionCopy {
  return LEGAL_SECTIONS.find((item) => item.id === section) ?? LEGAL_SECTIONS[0]
}

export function LegalFooterBar({
  onOpenPolicy,
  className = 'disclaimer-bar',
  disclaimerText = 'Thông tin chỉ để tham khảo. Luôn đối chiếu văn bản chính thức và ngày hiệu lực trước khi áp dụng.',
}: {
  onOpenPolicy?: (section: PolicySection) => void
  className?: string
  disclaimerText?: string
}) {
  return (
    <div className={className} data-testid="legal-disclaimer">
      <p className="disclaimer">{disclaimerText}</p>
      <nav className="policy-links" aria-label="Thông tin pháp lý và chính sách" data-testid="policy-links">
        {LEGAL_SECTIONS.map((item) => (
          <a
            key={item.id}
            href={policyPath(item.id)}
            data-testid={`policy-link-${item.id}`}
            onClick={(event) => {
              if (
                onOpenPolicy &&
                event.button === 0 &&
                !event.metaKey &&
                !event.ctrlKey &&
                !event.shiftKey &&
                !event.altKey
              ) {
                event.preventDefault()
                onOpenPolicy(item.id)
              }
            }}
          >
            {item.label}
          </a>
        ))}
      </nav>
    </div>
  )
}

export function LegalPolicyDialog({
  section,
  onSelectSection,
  onClose,
}: {
  section: PolicySection | null
  onSelectSection: (section: PolicySection) => void
  onClose: () => void
}) {
  const active = getSection(section ?? 'disclaimer')

  return (
    <Dialog.Root open={section !== null} onOpenChange={(open) => { if (!open) onClose() }}>
      <Dialog.Portal>
        <Dialog.Overlay className="drawer-overlay" />
        <Dialog.Content className="legal-policy-dialog" data-testid="legal-policy-dialog">
          <div className="legal-policy-header">
            <div className="legal-policy-heading">
              <span className="legal-policy-badge">
                <ShieldAlert size={14} aria-hidden="true" />
                Thông tin tuân thủ &amp; pháp lý
              </span>
              <Dialog.Title>{active.title}</Dialog.Title>
              <Dialog.Description>{active.subtitle}</Dialog.Description>
            </div>
            <button
              type="button"
              className="drawer-close"
              onClick={onClose}
              aria-label="Đóng thông tin pháp lý"
            >
              <X size={18} />
            </button>
          </div>

          <div className="policy-tabs" role="tablist" aria-label="Chuyển mục chính sách">
            {LEGAL_SECTIONS.map((item) => (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={item.id === active.id}
                data-active={item.id === active.id}
                data-testid={`policy-tab-${item.id}`}
                onClick={() => onSelectSection(item.id)}
              >
                {sectionIcon(item.id)}
                <span>{item.label}</span>
              </button>
            ))}
          </div>

          <div className="policy-body" role="tabpanel" aria-label={active.title}>
            {active.bullets.map((bullet) => (
              <section key={bullet.heading} className="policy-section-card">
                <h3>{bullet.heading}</h3>
                <p>{bullet.detail}</p>
              </section>
            ))}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

export function LegalPolicyPage({
  section,
  onSelectSection,
  onBackToChat,
  onBackHome,
}: {
  section: PolicySection
  onSelectSection: (section: PolicySection) => void
  onBackToChat: () => void
  onBackHome: () => void
}) {
  const active = getSection(section)

  return (
    <div className="legal-policy-page" data-testid="legal-policy-page">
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
        <div className="legal-page-nav-actions">
          <button type="button" className="inline-action" onClick={onBackHome}>
            <ArrowLeft size={15} aria-hidden="true" />
            Trang chủ
          </button>
          <button type="button" className="send-button legal-chat-cta" onClick={onBackToChat}>
            Quay lại chat
          </button>
        </div>
      </header>

      <main className="legal-policy-main">
        <div className="policy-tabs" role="tablist" aria-label="Tài liệu pháp lý">
          {LEGAL_SECTIONS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={item.id === active.id}
              data-active={item.id === active.id}
              data-testid={`policy-tab-${item.id}`}
              onClick={() => onSelectSection(item.id)}
            >
              {sectionIcon(item.id)}
              <span>{item.label}</span>
            </button>
          ))}
        </div>

        <article className="legal-policy-article" aria-labelledby="legal-policy-title">
          <h1 id="legal-policy-title">{active.title}</h1>
          <p className="legal-policy-subtitle">{active.subtitle}</p>
          <div className="policy-body">
            {active.bullets.map((bullet) => (
              <section key={bullet.heading} className="policy-section-card">
                <h2>{bullet.heading}</h2>
                <p>{bullet.detail}</p>
              </section>
            ))}
          </div>
        </article>
      </main>
    </div>
  )
}
