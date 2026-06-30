import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import OpsUsageDashboard from './OpsUsageDashboard.tsx'

const OPS_HOST = import.meta.env.VITE_TRAFFIC_RAG_OPS_HOST ?? 'opshoidapgiaothong.pqt69.site'
const isOpsSurface = window.location.hostname === OPS_HOST || window.location.pathname.startsWith('/ops-preview')

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {isOpsSurface ? <OpsUsageDashboard /> : <App />}
  </StrictMode>,
)
