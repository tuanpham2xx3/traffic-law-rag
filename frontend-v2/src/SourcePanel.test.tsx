import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SourcePanel } from './components/SourcePanel'
import type { Citation } from './types'

afterEach(() => {
  cleanup()
})

describe('SourcePanel', () => {
  it('renders resolved public legal text and provision metadata as text', async () => {
    const citations: Citation[] = [
      {
        id: 'LAW-TTATGTDB-2024::dieu_6::khoan_5::diem_d::0123',
        docId: 'LAW-TTATGTDB-2024',
        title: 'Luat Trat tu, an toan giao thong duong bo 2024',
        officialSymbol: '36/2024/QH15',
        provision: 'Dieu 6 khoan 5 diem d',
        effectiveDate: '2025-01-01',
        effectiveDateVerified: true,
        verifierStatus: 'passed',
        articlePath: { chapter: 'Chương II', section: 'Mục 1', article: 'Điều 6' },
        headingChain: ['Chương II', 'Mục 1', 'Điều 6. Quy định chi tiết'],
        fullText: 'Nguyen van quy dinh public ve trat tu an toan giao thong.',
        contentHash: 'sha256:abcdef1234567890',
        corpusVersion: 'corpus-v1-local-20260628',
        pageStart: 12,
        sourceUrl: 'https://apipl.tuanpq.com/v1/documents/LAW-TTATGTDB-2024/pdf#page=12',
      },
    ]

    render(<SourcePanel citations={citations} selected={citations[0]} onSelect={vi.fn()} />)

    expect(screen.getAllByText('Luat Trat tu, an toan giao thong duong bo 2024')).toHaveLength(1)
    expect(screen.getByText('36/2024/QH15')).toBeTruthy()
    expect(screen.getAllByText('Dieu 6 khoan 5 diem d')).toHaveLength(1)
    expect(screen.getByText('01/01/2025')).toBeTruthy()
    const breadcrumb = screen.getByText('Cấu trúc văn bản').closest('details')
    expect(breadcrumb?.hasAttribute('open')).toBe(false)
    expect(screen.getAllByText('Chương II')).toHaveLength(1)
    expect(screen.queryByText('Điều 6. Quy định chi tiết')).toBeNull()
    expect(screen.getByText('Nguyen van quy dinh public ve trat tu an toan giao thong.')).toBeTruthy()
    const pdfLink = screen.getByRole('link', { name: 'Mở văn bản gốc tại trang 12' })
    expect(pdfLink.getAttribute('href')).toBe('https://apipl.tuanpq.com/v1/documents/LAW-TTATGTDB-2024/pdf#page=12')
    expect(pdfLink.getAttribute('target')).toBe('_blank')
    expect(document.body.textContent).not.toContain('corpus-v1-local-20260628')
    expect(document.body.textContent).not.toContain('sha256:')
    await waitFor(() => expect(document.activeElement?.className).not.toContain('source-detail'))
  })

  it('fails closed for missing date verification without inferring it from source status', () => {
    const citation: Citation = {
      id: 'chunk-verified-source',
      title: 'Nguồn kiểm thử',
      provision: 'Điều 1',
      effectiveDate: '2025-01-01',
      verifierStatus: 'passed',
    }

    render(<SourcePanel citations={[citation]} selected={citation} onSelect={vi.fn()} />)

    expect(screen.getByText('Đã xác minh')).toBeTruthy()
    expect(screen.getByText('Chưa xác minh')).toBeTruthy()
    expect(screen.queryByText('01/01/2025')).toBeNull()
  })

  it('treats a missing verifier status as unverified', () => {
    const citation: Citation = { id: 'chunk-unknown', title: 'Nguồn', provision: 'Điều 1' }
    render(<SourcePanel citations={[citation]} selected={citation} onSelect={vi.fn()} />)
    expect(screen.getAllByText('Chưa xác minh')).toHaveLength(2)
  })

  it('shows a controlled unavailable state and does not expose source internals or raw HTML markup', () => {
    const citations: Citation[] = [
      {
        id: 'chunk-unknown',
        title: '<strong>Khong render HTML</strong>',
        provision: 'chunk-unknown',
        fullText: '<img src=x onerror=alert(1)>Noi dung dang text',
        sourceUnavailable: true,
        source_md: 'C:\\private\\source.md',
        source_url: 'file:///C:/private/source.pdf',
        raw_path: '/var/private/source.pdf',
        provider_payload: '{"secret":"raw"}',
      } as Citation & { source_md: string; source_url: string; raw_path: string; provider_payload: string },
    ]

    const { container } = render(<SourcePanel citations={citations} selected={citations[0]} onSelect={vi.fn()} />)

    expect(screen.getByText('Chưa tải được chi tiết nguồn. Bạn có thể thử mở lại sau.')).toBeTruthy()
    expect(screen.getAllByText('<strong>Khong render HTML</strong>')).toHaveLength(1)
    expect(screen.getByText('<img src=x onerror=alert(1)>Noi dung dang text')).toBeTruthy()
    expect(container.querySelector('img')).toBeNull()
    expect(container.innerHTML).toContain('&lt;strong&gt;Khong render HTML&lt;/strong&gt;')
    expect(container.innerHTML).not.toContain('<img src=x')
    expect(container.textContent).not.toContain('source_md')
    expect(container.textContent).not.toContain('source_url')
    expect(container.textContent).not.toContain('raw_path')
    expect(container.textContent).not.toContain('provider_payload')
    expect(container.textContent).not.toContain('C:\\')
    expect(container.textContent).not.toContain('file:///')
    expect(container.textContent).not.toContain('/var/')
    expect(container.textContent).not.toContain('raw')
  })
})
