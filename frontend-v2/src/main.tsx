import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import OpsUsageDashboard from './OpsUsageDashboard.tsx'
import { CitationPdfViewer } from './components/CitationPdfViewer.tsx'
import { citationIdFromViewerUrl, DEFAULT_OPS_HOST, isOpsSurface } from './lib/routes.ts'

const OPS_HOST = import.meta.env.VITE_TRAFFIC_RAG_OPS_HOST ?? DEFAULT_OPS_HOST
const renderOpsSurface = isOpsSurface({
  hostname: window.location.hostname,
  pathname: window.location.pathname,
  opsHost: OPS_HOST,
})
const viewerCitationId = citationIdFromViewerUrl(window.location)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {renderOpsSurface ? <OpsUsageDashboard /> : window.location.pathname === '/viewer'
      ? <CitationPdfViewer citationId={viewerCitationId} />
      : <App />}
  </StrictMode>,
)
