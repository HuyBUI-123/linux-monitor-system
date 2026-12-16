// Resolve the backend address, in order of priority:
//   1. VITE_API_URL env var (set in web/.env or via Vite config)
//   2. the backend port baked into the build via VITE_BACKEND_PORT
//      (default 8000, the port `python -m monitor --serve` listens on)
//   3. same-hostname fallback: http://<page-host>:<backend-port>
// Example: page at http://192.168.1.10:5173 -> ws://192.168.1.10:8000/ws
const BACKEND_PORT = import.meta.env.VITE_BACKEND_PORT || 8000
const API_BASE =
  import.meta.env.VITE_API_URL ||
  `${location.protocol === 'https:' ? 'https' : 'http'}://${location.hostname}:${BACKEND_PORT}`

export function statsWebSocketUrl() {
  return API_BASE.replace(/^http/, 'ws') + '/ws'
}

export async function fetchStats() {
  const res = await fetch(`${API_BASE}/api/v1/stats`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}
