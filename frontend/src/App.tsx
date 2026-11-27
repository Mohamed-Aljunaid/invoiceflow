import { useCallback, useEffect, useState } from 'react'
import { API_URL, listInvoices, type InvoiceSummary } from './api'
import Export from './Export'
import InvoiceList from './InvoiceList'
import Review from './Review'
import Upload from './Upload'

export default function App() {
  const [invoices, setInvoices] = useState<InvoiceSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [openId, setOpenId] = useState<number | null>(null)

  const refresh = useCallback(() => {
    listInvoices()
      .then((list) => {
        setInvoices(list)
        setError(null)
      })
      .catch((e: Error) => setError(e.message))
  }, [])

  useEffect(refresh, [refresh])

  return (
    <main>
      <h1>InvoiceFlow</h1>
      {error && (
        <p role="alert" className="errors">
          Cannot reach the API at {API_URL}: {error}. Start it with: <code>uv run uvicorn api.main:app</code>
        </p>
      )}
      {openId !== null ? (
        <Review
          id={openId}
          onBack={() => {
            setOpenId(null)
            refresh()
          }}
        />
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
                <InvoiceList invoices={invoices} onOpen={setOpenId} />
              </>
            )}
          </section>
        </>
      )}
    </main>
  )
}
