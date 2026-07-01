const SAMPLE_QUESTIONS = [
  'Xe may khong doi mu bao hiem bi xu phat the nao?',
  'Quy dinh ve diem giay phep lai xe co hieu luc tu ngay nao?',
  'Vuot den do bi phat bao nhieu tien?',
]

export function EmptyState({ onPick }: { onPick: (text: string) => void | Promise<void> }) {
  return (
    <div className="empty-state">
      <p className="eyebrow">Hoi dap phap ly giao thong</p>
      <h2>Ban can tra cuu quy dinh nao?</h2>
      <p>
        Dat cau hoi cu the. Moi cau tra loi deu kem nguon de ban doi chieu.
      </p>
      <div className="sample-grid">
        {SAMPLE_QUESTIONS.map((sample) => (
          <button type="button" key={sample} onClick={() => void onPick(sample)}>
            {sample}
          </button>
        ))}
      </div>
    </div>
  )
}
