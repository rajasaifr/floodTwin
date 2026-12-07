// The production build is served by FastAPI on the same origin.
export const API = import.meta.env.VITE_BACKEND_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : window.location.origin)

export async function getJson<T = any>(path: string): Promise<T> {
  const response = await fetch(`${API}${path}`)
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`)
  return data as T
}

export async function postJson<T = any>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API}${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const data = await response.json()
  if (!response.ok) throw new Error(data.detail || `${response.status} ${response.statusText}`)
  return data as T
}
