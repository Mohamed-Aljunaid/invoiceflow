import { useEffect, useState } from 'react'
import {
  approveInvoice,
  deleteInvoice,
  getInvoice,
  pageUrl,
  saveInvoice,
  type Invoice,
  type InvoiceRecord,
  type LineItem,
} from './api'

const FIELDS: { key: string; label: string; type?: 'date' | 'textarea'; numeric?: boolean }[] = [
  { key: 'supplier.name', label: 'Supplier name' },
  { key: 'supplier.address', label: 'Supplier address', type: 'textarea' },
  { key: 'buyer.name', label: 'Buyer name' },
  { key: 'buyer.address', label: 'Buyer address', type: 'textarea' },
  { key: 'invoice_number', label: 'Invoice number' },
  { key: 'invoice_date', label: 'Invoice date', type: 'date' },
  { key: 'due_date', label: 'Due date', type: 'date' },
  { key: 'currency', label: 'Currency (ISO code)' },
  { key: 'subtotal', label: 'Subtotal', numeric: true },
  { key: 'discount', label: 'Discount', numeric: true },
  { key: 'tax', label: 'Tax', numeric: true },
  { key: 'total', label: 'Total', numeric: true },
]
const ITEM_COLUMNS: { key: keyof LineItem; label: string; numeric?: boolean }[] = [
  { key: 'description', label: 'Description' },
  { key: 'quantity', label: 'Quantity', numeric: true },
  { key: 'unit_price', label: 'Unit price', numeric: true },
  { key: 'line_total', label: 'Line total', numeric: true },
]
const EMPTY: Invoice = {
  supplier: { name: null, address: null },
  buyer: { name: null, address: null },
  invoice_number: null, invoice_date: null, due_date: null, currency: null,
  line_items: [], subtotal: null, discount: null, tax: null, total: null,
}

/** Read "supplier.name" style paths. */
function getPath(inv: Invoice, key: string): string | null {
  return key.split('.').reduce<unknown>((o, k) => (o as Record<string, unknown>)?.[k], inv) as string | null
}

/** Copy of the invoice with one path set; empty text becomes null. */
function setPath(inv: Invoice, key: string, value: string): Invoice {
  const copy = structuredClone(inv)
  const parts = key.split('.')
  const parent = parts.slice(0, -1).reduce<Record<string, unknown>>((o, k) => o[k] as Record<string, unknown>, copy)
  parent[parts.at(-1)!] = value.trim() === '' ? null : value
  return copy
}

export default function Review({ id, onBack }: { id: number; onBack: () => void }) {
  const [record, setRecord] = useState<InvoiceRecord | null>(null)
  const [form, setForm] = useState<Invoice>(EMPTY)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  function show(r: InvoiceRecord) {
    setRecord(r)
    setForm(r.invoice ?? EMPTY)
  }

  useEffect(() => {
    getInvoice(id).then(show).catch((e: Error) => setError(e.message))
  }, [id])

  async function act(action: () => Promise<InvoiceRecord>, done: string) {
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const r = await action()
      show({ ...r, pages: record?.pages ?? 0 })
      setMessage(done)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function remove(filename: string) {
    if (!window.confirm(`Delete ${filename} and its extracted data? This cannot be undone.`)) return
    setBusy(true)
    setError(null)
    try {
      await deleteInvoice(id)
      onBack()
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  if (!record) {
    return <p role={error ? 'alert' : 'status'}>{error ?? 'Loading…'}</p>
  }

  const dirty = JSON.stringify(form) !== JSON.stringify(record.invoice ?? EMPTY)
  const flagged = new Set(record.issues.flatMap((i) => i.fields))
  const isFlagged = (key: string) => flagged.has(key)
  const invalidProps = (key: string) => (isFlagged(key) ? { 'aria-invalid': true, 'aria-describedby': 'issues' } : {})
  const classes = (key: string, numeric?: boolean) =>
    [numeric && 'num', isFlagged(key) && 'flagged'].filter(Boolean).join(' ') || undefined

  function setItem(row: number, key: keyof LineItem, value: string) {
    if (key === 'description') {
      // the schema requires text here, so an emptied description stays "" instead of null
      setForm((f) => ({ ...f, line_items: f.line_items.map((li, i) => (i === row ? { ...li, description: value } : li)) }))
    } else {
      setForm((f) => setPath(f, `line_items.${row}.${key}`, value))
    }
  }

  return (
    <section aria-labelledby="review-heading">
      <p>
        <button type="button" className="secondary" onClick={onBack}>
          ← Back to all invoices
        </button>
      </p>
      <h2 id="review-heading">
        {record.filename}{' '}
        <span className={`badge ${record.status}`}>
          {record.status === 'approved' ? 'Approved' : 'Needs review'}
          {record.reviewed && ' (by a person)'}
        </span>
      </h2>

      <div className="review">
        <div className="pages card">
          {Array.from({ length: record.pages }, (_, n) => (
            <img key={n} src={pageUrl(id, n)} alt={`Page ${n + 1} of ${record.pages} of ${record.filename}`} />
          ))}
        </div>

        <form
          className="card fields"
          onSubmit={(e) => {
            e.preventDefault()
            void act(() => saveInvoice(id, form), 'Saved. The checks ran again; approve when the values are right.')
          }}
        >
          {record.issues.length > 0 ? (
            <div id="issues" className="issues" role="region" aria-label="Failed checks">
              <h3>Failed checks</h3>
              <ul>
                {record.issues.map((issue) => (
                  <li key={issue.message}>{issue.message}</li>
                ))}
              </ul>
            </div>
          ) : (
            <p className="ok">All checks passed.</p>
          )}

          <div className="grid">
            {FIELDS.map((f) => {
              const value = getPath(form, f.key) ?? ''
              const onChange = (v: string) => setForm((cur) => setPath(cur, f.key, v))
              return (
                <div key={f.key} className={f.key.startsWith('supplier.') || f.key.startsWith('buyer.') ? 'wide' : undefined}>
                  <label htmlFor={f.key}>
                    {f.label}
                    {isFlagged(f.key) && <span className="flag-text"> (check)</span>}
                  </label>
                  {f.type === 'textarea' ? (
                    <textarea
                      id={f.key}
                      rows={2}
                      value={value}
                      className={classes(f.key)}
                      onChange={(e) => onChange(e.target.value)}
                      {...invalidProps(f.key)}
                    />
                  ) : (
                    <input
                      id={f.key}
                      type={f.type ?? 'text'}
                      inputMode={f.numeric ? 'decimal' : undefined}
                      className={classes(f.key, f.numeric)}
                      value={value}
                      onChange={(e) => onChange(e.target.value)}
                      {...invalidProps(f.key)}
                    />
                  )}
                </div>
              )
            })}
          </div>

          <h3>Line items</h3>
          <table className={isFlagged('line_items') ? 'flagged' : undefined}>
            <thead>
              <tr>
                {ITEM_COLUMNS.map((c) => (
                  <th key={c.key} scope="col" className={c.numeric ? 'num' : undefined}>
                    {c.label}
                  </th>
                ))}
                <th scope="col">
                  <span className="visually-hidden">Remove</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {form.line_items.map((li, row) => (
                <tr key={row}>
                  {ITEM_COLUMNS.map((c) => (
                    <td key={c.key}>
                      <input
                        aria-label={`Line ${row + 1} ${c.label.toLowerCase()}`}
                        inputMode={c.numeric ? 'decimal' : undefined}
                        className={classes(`line_items.${row}.${c.key}`, c.numeric)}
                        value={li[c.key] ?? ''}
                        onChange={(e) => setItem(row, c.key, e.target.value)}
                        {...invalidProps(`line_items.${row}.${c.key}`)}
                      />
                    </td>
                  ))}
                  <td>
                    <button
                      type="button"
                      className="secondary"
                      aria-label={`Remove line ${row + 1}`}
                      onClick={() => setForm((f) => ({ ...f, line_items: f.line_items.filter((_, i) => i !== row) }))}
                    >
                      ✕
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            <button
              type="button"
              className="secondary"
              onClick={() =>
                setForm((f) => ({
                  ...f,
                  line_items: [...f.line_items, { description: '', quantity: null, unit_price: null, line_total: null }],
                }))
              }
            >
              Add line
            </button>
          </p>

          <div className="actions">
            <button type="submit" disabled={busy || !dirty}>
              Save corrections
            </button>
            <button
              type="button"
              disabled={busy || dirty || record.invoice === null || (record.status === 'approved' && record.reviewed)}
              onClick={() => void act(() => approveInvoice(id), 'Approved.')}
            >
              Approve
            </button>
            {dirty && <span>Save your corrections before approving.</span>}
            <button type="button" className="danger" disabled={busy} onClick={() => void remove(record.filename)}>
              Delete invoice
            </button>
          </div>
          <p role="status" aria-live="polite">
            {message}
          </p>
          {error && (
            <p role="alert" className="errors">
              {error}
            </p>
          )}
        </form>
      </div>
    </section>
  )
}
