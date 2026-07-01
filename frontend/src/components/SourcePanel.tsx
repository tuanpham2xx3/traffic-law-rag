import { FileText } from 'lucide-react'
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
          <p className="eyebrow">Nguon chinh thuc</p>
          <h2>Trich dan va hieu luc</h2>
        </div>
        <FileText size={19} />
      </div>
      {citations.length === 0 ? (
        <div className="source-empty">
          <p>Chua co trich dan. Khi cau tra loi duoc xac minh, nguon se hien tai day.</p>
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
                <strong>{citation.title ?? citation.id}</strong>
              </button>
            ))}
          </div>
          {active ? (
            <div className="source-detail">
              <span className="state-chip">{sourceStatusLabel(active.verifierStatus)}</span>
              <h3>{active.title ?? active.id}</h3>
              <dl>
                <div>
                  <dt>So hieu</dt>
                  <dd>{active.officialSymbol ?? active.docId ?? 'Chua co metadata'}</dd>
                </div>
                <div>
                  <dt>Dieu khoan</dt>
                  <dd>{active.provision ?? active.id}</dd>
                </div>
                <div>
                  <dt>Ngay hieu luc</dt>
                  <dd>{active.effectiveDate ?? 'Chua co metadata'}</dd>
                </div>
              </dl>
              {active.headingChain && active.headingChain.length > 0 ? (
                <p className="source-heading-chain">{active.headingChain.join(' / ')}</p>
              ) : null}
              {active.sourceUnavailable ? (
                <p>Chua tai duoc chi tiet nguon. Ban co the thu mo lai sau.</p>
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
  if (!status || status === 'verified' || status === 'passed') return 'Da xac minh'
  if (status === 'failed' || status === 'rejected') return 'Can kiem tra lai'
  return 'Dang doi chieu'
}
