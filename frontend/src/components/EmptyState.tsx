const SAMPLE_QUESTIONS = [
  'Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?',
  'Quy định về điểm giấy phép lái xe có hiệu lực từ ngày nào?',
  'Vượt đèn đỏ bị phạt bao nhiêu tiền?',
]

export function EmptyState({ onPick }: { onPick: (text: string) => void | Promise<void> }) {
  return (
    <div className="empty-state">
      <p className="eyebrow">Hỏi đáp pháp lý giao thông</p>
      <h2>Bạn cần tra cứu quy định nào?</h2>
      <p>
        Đặt câu hỏi cụ thể. Mỗi câu trả lời đều kèm nguồn để bạn đối chiếu.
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
