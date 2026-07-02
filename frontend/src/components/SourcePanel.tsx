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
              <button
                type="button"
                key={citation.id}
                data-active={active?.id === citation.id}
                onClick={() => onSelect(citation)}
              >
                <span>[{index + 1}]</span>
                <span className="source-list-copy">
                  <strong>{citation.title ?? citation.id}</strong>
                  {citation.provision ? <small>{citation.provision}</small> : null}
                </span>
              </button>
            ))}
          </div>
          {active ? (
            <div className="source-detail">
              <span className="state-chip">{sourceStatusLabel(active.verifierStatus)}</span>
              <h3>{active.title ?? active.id}</h3>
              <dl>
                <div>
                  <dt>Số hiệu</dt>
                  <dd>{active.officialSymbol ?? active.docId ?? 'Chưa có thông tin'}</dd>
                </div>
                <div>
                  <dt>Điều khoản</dt>
                  <dd>{active.provision ?? active.id}</dd>
                </div>
                <div>
                  <dt>Ngày hiệu lực</dt>
                  <dd>{active.effectiveDate ?? 'Chưa có thông tin'}</dd>
                </div>
              </dl>
              {active.headingChain && active.headingChain.length > 0 ? (
                <p className="source-heading-chain">{active.headingChain.join(' / ')}</p>
              ) : null}
              {active.sourceUnavailable ? (
                <p>Chưa tải được chi tiết nguồn. Bạn có thể thử mở lại sau.</p>
              ) : null}
              {active.fullText ?? active.text ?? active.excerpt ? (
                <pre className="source-full-text">{active.fullText ?? active.text ?? active.excerpt}</pre>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}

function sourceStatusLabel(status?: string) {
  if (!status || status === 'verified' || status === 'passed') return 'Đã xác minh'
  if (status === 'failed' || status === 'rejected') return 'Cần kiểm tra lại'
  return 'Đang đối chiếu'
}
