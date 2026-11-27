import { deleteInvoice } from './api'

/** Ask first, then delete the invoice; `done` runs afterwards (refresh the list or go back to it). */
export async function confirmDelete(inv: { id: number; filename: string }, done: () => void) {
  if (!window.confirm(`Delete ${inv.filename} and its extracted data? This cannot be undone.`)) return
  try {
    await deleteInvoice(inv.id)
  } catch (e) {
    window.alert(`Could not delete ${inv.filename}: ${(e as Error).message}`)
  }
  done()
}
