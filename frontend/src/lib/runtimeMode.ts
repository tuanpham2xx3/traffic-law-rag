export const APP_MODE = import.meta.env.VITE_TRAFFIC_RAG_APP_MODE?.trim() || 'production'

export const PUBLIC_DEMO = APP_MODE === 'demo_ip'
