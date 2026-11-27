import { useCallback, useEffect, useState } from 'react'
import { API_URL, listInvoices, type InvoiceSummary } from './api'
import Export from './Export'
import InvoiceList from './InvoiceList'
import Review from './Review'
import Upload from './Upload'

/** The open invoice comes from the address (#/invoices/5), so links and the back button work. */
function idFromHash(): number | null {
  const m = window.location.hash.match(/^#\/invoices\/(\d+)$/)
  return m ? Number(m[1]) : null
}

export default function App() {
  const [invoices, setInvoices] = useState<InvoiceSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [openId, setOpenId] = useState<number | null>(idFromHash)

  const refresh = useCallback(() => {
    listInvoices()
      .then((list) => {
        setInvoices(list)
        setError(null)
      })
      .catch((e: Error) => setError(e.message))
  }, [])

  useEffect(refresh, [refresh])

  useEffect(() => {
    const onHash = () => {
      const id = idFromHash()
      setOpenId(id)
      if (id === null) refresh() // back on the list: show changes made during review
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [refresh])

  const open = (id: number | null) => {
    window.location.hash = id === null ? '' : `#/invoices/${id}`
  }

  return (
    <main>
      <h1>InvoiceFlow</h1>
      {error && (
        <p role="alert" className="errors">
          Cannot reach the API at {API_URL}: {error}. Start it with: <code>uv run uvicorn api.main:app</code>
        </p>
      )}
      {openId !== null ? (
        <Review id={openId} onBack={() => open(null)} />
      ) : (
        <>
          <Upload onUploaded={refresh} />
          <section className="card" aria-labelledby="list-heading">
            <h2 id="list-heading">Invoices</h2>
            {invoices === null ? (
              <p>Loading…</p>
            ) : (
              <>
                <Export approved={invoices.filter((i) => i.status === 'approved').length} />
                <InvoiceList invoices={invoices} onOpen={open} onDeleted={refresh} />
              </>
            )}
          </section>
        </>
      )}
    </main>
  )
}
