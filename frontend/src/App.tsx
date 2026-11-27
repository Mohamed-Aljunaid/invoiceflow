import { useEffect, useState } from 'react'
import { API_URL, getHealth, type Health } from './api'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getHealth().then(setHealth).catch((e: Error) => setError(e.message))
  }, [])

  return (
    <main>
      <h1>InvoiceFlow</h1>
      <p role="status">
        {health && `API connected (${health.provider}).`}
        {error && `Cannot reach the API at ${API_URL}: ${error}. Start it with: uv run uvicorn api.main:app`}
        {!health && !error && 'Connecting to the API…'}
      </p>
    </main>
  )
}
