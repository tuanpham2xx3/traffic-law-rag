const SAMPLE_QUESTIONS = [
  'Xe may khong doi mu bao hiem bi xu phat the nao?',
  'Quy dinh ve diem giay phep lai xe co hieu luc tu ngay nao?',
  'Nguon nao dang duoc dung de tra loi cau hoi nay?',
]

export function EmptyState({ onPick }: { onPick: (text: string) => void | Promise<void> }) {
  return (
    <div className="empty-state">
      <p className="eyebrow">Tra loi co nguon</p>
      <h2>Hoi mot cau, xem nguon truoc khi tin.</h2>
      <p>
        Cau tra loi chi hien thi sau khi he thong truy xuat va doi chieu nguon phap ly lien quan.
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
