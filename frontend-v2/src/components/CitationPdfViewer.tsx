import { useEffect, useMemo, useState } from 'react'
import { ArrowLeft, ExternalLink } from 'lucide-react'
import { createSession, resolveCitations } from '../lib/api'
import { citationDisplay } from '../lib/citationDisplay'
import type { Citation } from '../types'

export function CitationPdfViewer({ citationId }: { citationId: string | null }) {
  const [citation, setCitation] = useState<Citation | null>(null)
  const [status, setStatus] = useState('Đang tải nguồn pháp lý…')
  const [error, setError] = useState('')

  useEffect(() => {
    if (!citationId) {
      setError('Liên kết thiếu mã trích dẫn.')
      return
    }
    let cancelled = false
    void createSession()
      .then(() => resolveCitations([citationId]))
      .then(([resolved]) => {
        if (cancelled) return
        if (!resolved) throw new Error('Không tìm thấy trích dẫn.')
        if (!(resolved.pdfUrl || resolved.pdfPageUrl || resolved.sourceUrl)) {
          throw new Error('Nguồn này chưa có bản PDF công khai.')
        }
        setCitation(resolved)
        setStatus('')
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(reason instanceof Error ? reason.message : 'Không thể mở văn bản.')
      })
    return () => {
      cancelled = true
    }
  }, [citationId])

  const display = useMemo(() => citation ? citationDisplay(citation) : null, [citation])
  const page = citation?.pageStart ?? citation?.pageEnd ?? 1
  const pdfUrl = pdfPageUrl(citation, page)
  const evidenceText = citation?.fullText ?? citation?.text ?? citation?.excerpt

  return (
    <main className="pdf-viewer-shell">
      <header className="pdf-viewer-header">
        <a href="/chat" className="pdf-viewer-back"><ArrowLeft size={18} /> Quay lại hội thoại</a>
        <div className="pdf-viewer-title">
          <span>Văn bản pháp luật</span>
          <strong>{display?.title ?? 'Nguồn trích dẫn'}</strong>
          {display ? <small>{display.provision} · trang {page}</small> : null}
        </div>
        {pdfUrl ? <a href={pdfUrl} target="_blank" rel="noreferrer" className="pdf-viewer-original">Mở toàn màn hình <ExternalLink size={16} /></a> : <span />}
      </header>

      {error ? <section className="pdf-viewer-message" role="alert"><strong>Không mở được tài liệu</strong><p>{error}</p></section> : null}
      {!error && status ? <section className="pdf-viewer-message" aria-live="polite">{status}</section> : null}
      {pdfUrl ? (
        <div className="pdf-workspace">
          <section className="pdf-native-frame" aria-label="Nội dung PDF">
            <iframe src={pdfUrl} title={`${display?.title ?? 'Văn bản pháp luật'} — trang ${page}`} />
          </section>
          {evidenceText ? (
            <aside className="pdf-evidence-card" aria-label="Đoạn luật áp dụng">
              <span>Đoạn luật áp dụng</span>
              <mark>{evidenceText}</mark>
              <small>PDF đã mở đúng trang nguồn. Bạn có thể bôi, sao chép hoặc tìm kiếm trực tiếp trong trình xem tài liệu.</small>
            </aside>
          ) : null}
        </div>
      ) : null}
    </main>
  )
}

function pdfPageUrl(citation: Citation | null, page: number): string | undefined {
  const raw = citation?.pdfUrl ?? citation?.pdfPageUrl ?? citation?.sourceUrl
  if (!raw) return undefined
  const url = new URL(raw, window.location.origin)
  url.hash = `page=${Math.max(1, page)}`
  return url.toString()
}
