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
        verifierStatus: 'passed',
        fullText: 'Nguyen van quy dinh public ve trat tu an toan giao thong.',
        contentHash: 'sha256:abcdef1234567890',
        corpusVersion: 'corpus-v1-local-20260628',
      },
    ]

    render(<SourcePanel citations={citations} selected={citations[0]} onSelect={vi.fn()} />)

    expect(screen.getAllByText('Luat Trat tu, an toan giao thong duong bo 2024')).toHaveLength(2)
    expect(screen.getByText('36/2024/QH15')).toBeTruthy()
    expect(screen.getByText('Dieu 6 khoan 5 diem d')).toBeTruthy()
    expect(screen.getByText('Nguyen van quy dinh public ve trat tu an toan giao thong.')).toBeTruthy()
    expect(screen.getByText(/Corpus corpus-v1-local-20260628/)).toBeTruthy()
    await waitFor(() => expect(document.activeElement?.className).toContain('source-detail'))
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
      } as Citation & { source_md: string },
    ]

    const { container } = render(<SourcePanel citations={citations} selected={citations[0]} onSelect={vi.fn()} />)

    expect(screen.getByText('Chua tai duoc chi tiet nguon. Citation ID van duoc giu de kiem tra lai.')).toBeTruthy()
    expect(screen.getAllByText('<strong>Khong render HTML</strong>')).toHaveLength(2)
    expect(screen.getByText('<img src=x onerror=alert(1)>Noi dung dang text')).toBeTruthy()
    expect(container.querySelector('img')).toBeNull()
    expect(container.innerHTML).toContain('&lt;strong&gt;Khong render HTML&lt;/strong&gt;')
    expect(container.innerHTML).not.toContain('<img src=x')
    expect(container.textContent).not.toContain('source_md')
    expect(container.textContent).not.toContain('C:\\')
    expect(container.textContent).not.toContain('/var/')
  })
})
