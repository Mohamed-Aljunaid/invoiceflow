// Client for the InvoiceFlow API (FastAPI, see api/main.py).

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

/** GET a JSON endpoint; throws with the server's message on an error status. */
async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`)
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`)
  return res.json() as Promise<T>
}

export type Health = { status: string; provider: string }

export const getHealth = () => getJson<Health>('/health')
