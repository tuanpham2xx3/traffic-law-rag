type SampleItem = {
  badge: string
  question: string
}

const SAMPLE_QUESTIONS: readonly SampleItem[] = [
  {
    badge: 'Đa mệnh đề · NĐ 168',
    question:
      'Xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông bị phạt tiền bao nhiêu và bị trừ bao nhiêu điểm giấy phép lái xe?',
  },
  {
    badge: 'Biên tốc độ · Ô tô',
    question:
      'Theo Nghị định 168/2024/NĐ-CP, ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt tiền bao nhiêu?',
  },
  {
    badge: 'Chuyển tiếp · Luật 2024',
    question:
      'GPLX hạng A1 cấp trước ngày Luật mới có hiệu lực, nếu chưa đổi thì được tiếp tục lái loại xe nào?',
  },
  {
    badge: 'Xe máy · NĐ 168',
    question: 'Xe máy không đội mũ bảo hiểm bị xử phạt thế nào?',
  },
  {
    badge: 'Đa mệnh đề · Xe máy',
    question: 'Vượt đèn đỏ xe máy bị phạt bao nhiêu tiền và bị trừ mấy điểm giấy phép lái xe?',
  },
  {
    badge: 'Kiểm định · TT 47',
    question:
      'Vì sao xe mô tô, xe gắn máy không kiểm định toàn bộ an toàn kỹ thuật như ô tô và chứng nhận kiểm định khí thải được cấp dưới dạng nào?',
  },
]

export function EmptyState({ onPick }: { onPick: (text: string) => void | Promise<void> }) {
  return (
    <div className="empty-state">
      <p className="eyebrow">Hỏi đáp pháp lý giao thông · Dẫn nguồn chính thức</p>
      <h2>Bạn cần tra cứu quy định nào?</h2>
      <p>
        Đặt câu hỏi trực tiếp hoặc chọn một tình huống mẫu bên dưới. Mỗi câu trả lời đều kèm trích dẫn điều khoản và văn bản gốc để đối chiếu.
      </p>
      <div className="sample-grid">
        {SAMPLE_QUESTIONS.map((sample) => (
          <button
            type="button"
            key={sample.question}
            className="sample-card"
            data-testid="sample-card"
            aria-label={sample.question}
            onClick={() => void onPick(sample.question)}
          >
            <span className="sample-badge" aria-hidden="true">
              {sample.badge}
            </span>
            <span className="sample-question">{sample.question}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
