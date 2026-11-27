import { exportUrl } from './api'

/** Download approved invoices. Links (not buttons): the server sends them as file downloads. */
export default function Export({ approved }: { approved: number }) {
  if (approved === 0) {
    return <p>Approve an invoice to export it.</p>
  }
  return (
    <p className="export">
      Export {approved} approved invoice{approved === 1 ? '' : 's'}:{' '}
      <a className="button" href={exportUrl('xlsx')} download>
        Excel (.xlsx)
      </a>{' '}
      <a className="button secondary" href={exportUrl('csv')} download>
        CSV
      </a>
    </p>
  )
}
