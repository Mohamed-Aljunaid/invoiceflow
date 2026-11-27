// Client for the InvoiceFlow API (FastAPI, see api/main.py).

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

/** Fetch JSON; throws with the server's message on an error status. */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init)
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new Error(body?.detail ? String(body.detail) : `${res.status} ${res.statusText}`)
  }
  return res.json() as Promise<T>
}

export type Health = { status: string; provider: string }
export type Status = 'approved' | 'needs_review'

/** One row of GET /invoices. Amounts are exact decimal strings. */
export type InvoiceSummary = {
  id: number
  filename: string
  status: Status
  reviewed: boolean
  supplier: string | null
  invoice_number: string | null
  total: string | null
  currency: string | null
  issues: number
  created_at: string
}

export const getHealth = () => request<Health>('/health')

export const listInvoices = () => request<InvoiceSummary[]>('/invoices')

/** Upload one file; the server reads it with the agent before answering (several seconds). */
export function uploadInvoice(file: File) {
  const form = new FormData()
  form.append('file', file)
  return request<{ id: number; status: Status }>('/invoices', { method: 'POST', body: form })
}
