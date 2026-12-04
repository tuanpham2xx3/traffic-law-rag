import { useCallback, useEffect, useMemo, useState } from 'react'
import { Activity, AlertTriangle, Clock3, RefreshCw, ServerCog } from 'lucide-react'
import { getApiUsage, type ApiUsageStatus } from './lib/api'

const REFRESH_MS = 30_000

function percent(value: number | undefined): string {
  return `${Math.round((value ?? 0) * 100)}%`
}

function formatNumber(value: number | null): string {
  return value === null ? 'Không giới hạn' : new Intl.NumberFormat('vi-VN').format(value)
}

function formatReset(epochSeconds: number): string {
  return new Intl.DateTimeFormat('vi-VN', {
    dateStyle: 'short',
    timeStyle: 'medium',
  }).format(new Date(epochSeconds * 1000))
}

function UsageMeter({ label, used, limit, ratio }: {
  label: string
  used: number
  limit: number | null
  ratio?: number
}) {
  const bounded = Math.min(100, Math.max(0, (ratio ?? 0) * 100))
  return (
    <div className="ops-meter">
      <div className="ops-meter-label">
        <span>{label}</span>
        <strong>{formatNumber(used)} / {formatNumber(limit)}</strong>
      </div>
      <div className="ops-meter-track" aria-hidden="true">
        <span style={{ width: `${bounded}%` }} />
      </div>
      <span className="sr-only">{label} đang sử dụng {percent(ratio)}</span>
    </div>
  )
}

export default function OpsUsageDashboard() {
  const [models, setModels] = useState<ApiUsageStatus[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)

  const refresh = useCallback(async () => {
    try {
      const next = await getApiUsage()
      setModels(next)
      setUpdatedAt(new Date())
      setError('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Không tải được dữ liệu quota.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
    const timer = window.setInterval(() => void refresh(), REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [refresh])

  const criticalCount = useMemo(
    () => models.filter((model) => model.alert_level === 'critical').length,
    [models],
  )

  return (
    <main className="ops-shell">
      <header className="ops-header">
        <div>
          <div className="ops-brand"><ServerCog size={20} aria-hidden="true" /> Traffic RAG Ops</div>
          <h1>API usage</h1>
          <p>Theo dõi quota theo từng Google project và model. API key không xuất hiện tại đây.</p>
        </div>
        <button className="ops-refresh" type="button" onClick={() => void refresh()} disabled={loading}>
          <RefreshCw size={17} aria-hidden="true" />
          {loading ? 'Đang tải' : 'Làm mới'}
        </button>
      </header>

      <section className="ops-summary" aria-label="Tóm tắt vận hành">
        <div><Activity size={18} /><span>Project và model</span><strong>{models.length}</strong></div>
        <div><AlertTriangle size={18} /><span>Critical</span><strong>{criticalCount}</strong></div>
        <div><Clock3 size={18} /><span>Cập nhật</span><strong>{updatedAt?.toLocaleTimeString('vi-VN') ?? 'Chưa có'}</strong></div>
      </section>

      {error && <div className="ops-error" role="alert">{error}</div>}

      {!loading && !error && models.length === 0 && (
        <div className="ops-empty">Usage tracking chưa có project/model đang hoạt động.</div>
      )}

      <section className="ops-grid" aria-live="polite">
        {models.map((model) => (
          <article className="ops-model" key={`${model.project_id}:${model.model_id}`}>
            <div className="ops-model-head">
              <div>
                <span className="ops-project">{model.project_id}</span>
                <h2>{model.model_id}</h2>
              </div>
              <span className={`ops-status ops-status-${model.alert_level}`}>{model.alert_level}</span>
            </div>

            <UsageMeter label="RPM" used={model.usage.rpm} limit={model.limits.rpm} ratio={model.utilization.rpm} />
            <UsageMeter label="TPM input" used={model.usage.input_tpm} limit={model.limits.tpm} ratio={model.utilization.tpm} />
            <UsageMeter label="RPD" used={model.usage.rpd} limit={model.limits.rpd} ratio={model.utilization.rpd} />

            <dl className="ops-token-grid">
              <div><dt>Input hôm nay</dt><dd>{formatNumber(model.usage.daily_input_tokens)}</dd></div>
              <div><dt>Output hôm nay</dt><dd>{formatNumber(model.usage.daily_output_tokens)}</dd></div>
              <div><dt>Thought hôm nay</dt><dd>{formatNumber(model.usage.daily_thought_tokens)}</dd></div>
              <div><dt>Tổng token</dt><dd>{formatNumber(model.usage.daily_total_tokens)}</dd></div>
            </dl>

            <div className="ops-resets">
              <span>RPM reset: {formatReset(model.minute_reset_at)}</span>
              <span>RPD reset: {formatReset(model.daily_reset_at)}</span>
            </div>
          </article>
        ))}
      </section>
    </main>
  )
}
