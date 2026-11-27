// Client for the InvoiceFlow API (FastAPI, see api/main.py).

// Dev server (npm run dev): the API runs separately on port 8000. Built app: served by the API itself.
export const API_URL: string = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : '')

/** Fetch JSON; throws with the server's message on an error status. */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init)
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new Error(errorText(body?.detail) ?? `${res.status} ${res.statusText}`)
  }
  return res.json() as Promise<T>
}

/** FastAPI sends a string, or a list of {loc, msg} for invalid input. */
function errorText(detail: unknown): string | null {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`).join('; ')
  }
  return null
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

export type Party = { name: string | null; address: string | null }

export type LineItem = {
  description: string
  quantity: string | null
  unit_price: string | null
  line_total: string | null
}

/** The extracted invoice (schema/invoice.py). Amounts are exact decimal strings, dates YYYY-MM-DD. */
export type Invoice = {
  supplier: Party
  buyer: Party
  invoice_number: string | null
  invoice_date: string | null
  due_date: string | null
  currency: string | null
  line_items: LineItem[]
  subtotal: string | null
  discount: string | null
  tax: string | null
  total: string | null
}

/** A failed check; `fields` name what to highlight, e.g. "total" or "line_items.2.line_total". */
export type Issue = { check: string; fields: string[]; message: string }

export type InvoiceRecord = {
  id: number
  filename: string
  status: Status
  reviewed: boolean
  invoice: Invoice | null
  issues: Issue[]
  attempts: number
  pages: number
}

export const getHealth = () => request<Health>('/health')

export const getInvoice = (id: number) => request<InvoiceRecord>(`/invoices/${id}`)

/** Download link for approved invoices (Excel has an extra sheet with the line items). */
export const exportUrl = (format: 'xlsx' | 'csv') => `${API_URL}/export?format=${format}`

export const pageUrl =(id: number, page: number) => `${API_URL}/invoices/${id}/pages/${page}`

/** Save corrections; the server checks them again and the invoice then needs approval. */
export const saveInvoice = (id: number, invoice: Invoice) =>
  request<InvoiceRecord>(`/invoices/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(invoice),
  })

/** Delete an invoice and its uploaded file (the server answers 204 with no body). */
export async function deleteInvoice(id: number): Promise<void> {
  const res = await fetch(`${API_URL}/invoices/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
}

export const approveInvoice =(id: number) => request<InvoiceRecord>(`/invoices/${id}/approve`, { method: 'POST' })

export const listInvoices = () => request<InvoiceSummary[]>('/invoices')

/** Upload one file; the server reads it with the agent before answering (several seconds). */
export function uploadInvoice(file: File) {
  const form = new FormData()
  form.append('file', file)
  return request<{ id: number; status: Status }>('/invoices', { method: 'POST', body: form })
}
