import { citationDisplay, formatLegalDate } from '../lib/citationDisplay'
import { citationViewerPath } from '../lib/routes'
import type { Citation } from '../types'

export function SourcePanel({
  citations,
  selected,
  onSelect,
}: {
  citations: Citation[]
  selected: Citation | null
  onSelect: (citation: Citation) => void
}) {
  const active = selected ?? citations[0]

  return (
    <div className="source-inner">
      <div className="source-header">
        <div>
          <p className="eyebrow">Nguồn chính thức</p>
          <h2>Trích dẫn và hiệu lực</h2>
        </div>
      </div>
      {citations.length === 0 ? (
        <div className="source-empty">
          <p>Chưa có trích dẫn. Khi câu trả lời được xác minh, nguồn sẽ hiện tại đây.</p>
        </div>
      ) : (
        <>
          <div className="source-list">
            {citations.map((citation, index) => (
              <SourceListItem
                key={citation.id}
                citation={citation}
                index={index}
                active={active?.id === citation.id}
                onSelect={onSelect}
              />
            ))}
          </div>
          {active ? <SourceDetail citation={active} /> : null}
        </>
      )}
    </div>
  )
}

function SourceListItem({
  citation,
  index,
  active,
  onSelect,
}: {
  citation: Citation
  index: number
  active: boolean
  onSelect: (citation: Citation) => void
}) {
  const display = citationDisplay(citation)

  return (
    <button
      type="button"
      data-active={active}
      title={display.raw}
      aria-label={`Chọn nguồn ${index + 1}: ${display.compact}`}
      onClick={() => onSelect(citation)}
    >
      <span>[{index + 1}]</span>
      <span className="source-list-copy">
        <h3>{display.title}</h3>
        <small>{display.provision}</small>
      </span>
    </button>
  )
}

function SourceDetail({ citation }: { citation: Citation }) {
  const display = citationDisplay(citation)
  const effectiveDate =
    citation.effectiveDateVerified === true ? formatLegalDate(citation.effectiveDate) : null
  const breadcrumb = citationBreadcrumb(citation)
  const sourceHref = citation.pdfUrl || citation.pdfPageUrl || citation.sourceUrl
    ? citationViewerPath(citation.id)
    : undefined

  return (
    <div className="source-detail" aria-label={`Chi tiết nguồn: ${display.compact}`}>
      <span className="state-chip">{sourceStatusLabel(citation.verifierStatus)}</span>
      {citation.scopeLabel ? <span className="state-chip">{citation.scopeLabel}</span> : null}
      <dl>
        <div>
          <dt>Số hiệu</dt>
          <dd>{citation.officialSymbol ?? citation.docId ?? 'Chưa có thông tin'}</dd>
        </div>
        <div>
          <dt>Ngày hiệu lực</dt>
          <dd>{effectiveDate ?? 'Chưa xác minh'}</dd>
        </div>
      </dl>
      {breadcrumb.length > 0 ? (
        <details className="source-breadcrumb">
          <summary>Cấu trúc văn bản</summary>
          <ol aria-label="Đường dẫn điều khoản">
            {breadcrumb.map((heading) => <li key={heading}>{heading}</li>)}
          </ol>
        </details>
      ) : null}
      {sourceHref ? (
        <a
          className="source-open-pdf"
          href={sourceHref}
          target="_blank"
          rel="noreferrer"
        >
          Mở PDF tại trang {citation.pageStart ?? citation.pageEnd ?? 'nguồn'}
        </a>
      ) : null}
      {citation.sourceUnavailable ? (
        <p>Chưa tải được chi tiết nguồn. Bạn có thể thử mở lại sau.</p>
      ) : null}
      <p className="source-legal-note" data-testid="source-legal-note">
        Nội dung trích dẫn phục vụ đối chiếu tham khảo. Luôn kiểm tra văn bản gốc và tình trạng hiệu lực hiện hành.
      </p>
      {citation.fullText ?? citation.text ?? citation.excerpt ? (
        <pre className="source-full-text">{citation.fullText ?? citation.text ?? citation.excerpt}</pre>
      ) : null}
    </div>
  )
}

function sourceStatusLabel(status?: string) {
  if (status === 'verified' || status === 'passed') return 'Đã xác minh'
  if (status === 'failed' || status === 'rejected') return 'Cần kiểm tra lại'
  if (!status) return 'Chưa xác minh'
  return 'Đang đối chiếu'
}

function citationBreadcrumb(citation: Citation): string[] {
  const structured = [citation.articlePath?.chapter, citation.articlePath?.section].filter(
    (value): value is string => Boolean(value?.trim()),
  )
  const headings = structured.length > 0 ? structured : (citation.headingChain ?? []).slice(0, -1)
  return [...new Set(headings.map((heading) => heading.trim()).filter(Boolean))]
}
