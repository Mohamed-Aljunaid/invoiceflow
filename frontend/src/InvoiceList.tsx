import type { InvoiceSummary } from './api'

const STATUS_TEXT = { approved: 'Approved', needs_review: 'Needs review' } as const

/** Table of processed invoices, newest first. */
export default function InvoiceList({ invoices }: { invoices: InvoiceSummary[] }) {
  if (invoices.length === 0) {
    return <p>No invoices yet. Upload one above.</p>
  }
  return (
    <table>
      <caption>
        {invoices.length} invoice{invoices.length === 1 ? '' : 's'},{' '}
        {invoices.filter((i) => i.status === 'needs_review').length} need review
      </caption>
      <thead>
        <tr>
          <th scope="col">File</th>
          <th scope="col">Supplier</th>
          <th scope="col">Invoice no.</th>
          <th scope="col" className="num">
            Total
          </th>
          <th scope="col">Status</th>
          <th scope="col" className="num">
            Failed checks
          </th>
          <th scope="col">Uploaded</th>
        </tr>
      </thead>
      <tbody>
        {invoices.map((inv) => (
          <tr key={inv.id}>
            <td>{inv.filename}</td>
            <td>{inv.supplier ?? '–'}</td>
            <td>{inv.invoice_number ?? '–'}</td>
            <td className="num">{inv.total ? `${inv.total} ${inv.currency ?? ''}` : '–'}</td>
            <td>
              <span className={`badge ${inv.status}`}>
                {STATUS_TEXT[inv.status]}
                {inv.reviewed && ' (by a person)'}
              </span>
            </td>
            <td className="num">{inv.issues}</td>
            <td>{new Date(inv.created_at).toLocaleString()}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
