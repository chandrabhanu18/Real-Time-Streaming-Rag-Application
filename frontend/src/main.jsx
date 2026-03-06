import React, { useEffect, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'

function App() {
  const backendHttpUrl = import.meta.env.VITE_BACKEND_HTTP_URL || 'http://localhost:8000'
  const backendWsUrl = import.meta.env.VITE_BACKEND_WS_URL || 'ws://localhost:8000/query'

  const [query, setQuery] = useState('')
  const [answer, setAnswer] = useState('')
  const [citations, setCitations] = useState([])
  const [status, setStatus] = useState('disconnected')
  const [metrics, setMetrics] = useState(null)
  const [error, setError] = useState('')
  const [ingestStatus, setIngestStatus] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)

  const wsRef = useRef(null)
  const sessionId = useMemo(() => crypto.randomUUID(), [])

  useEffect(() => {
    const socket = new WebSocket(backendWsUrl)
    wsRef.current = socket

    socket.onopen = () => setStatus('connected')
    socket.onclose = () => setStatus('disconnected')
    socket.onerror = () => setError('WebSocket connection error')

    socket.onmessage = (event) => {
      const message = JSON.parse(event.data)
      const { type, payload } = message

      if (type === 'status') {
        setStatus(payload.message)
        return
      }

      if (type === 'token') {
        setAnswer((prev) => prev + payload)
        return
      }

      if (type === 'citation') {
        setCitations((prev) => {
          const key = `${payload.source}:${payload.page}`
          const exists = prev.some((item) => `${item.source}:${item.page}` === key)
          return exists ? prev : [...prev, payload]
        })
        return
      }

      if (type === 'meta') {
        setMetrics((prev) => ({ ...(prev || {}), ...payload }))
        return
      }

      if (type === 'done') {
        setMetrics((prev) => ({ ...(prev || {}), ...payload }))
        setIsStreaming(false)
        return
      }

      if (type === 'error') {
        setError(payload)
        setIsStreaming(false)
      }
    }

    return () => {
      socket.close()
    }
  }, [backendWsUrl])

  const submitQuery = () => {
    setAnswer('')
    setCitations([])
    setError('')
    setMetrics(null)
    setIsStreaming(true)

    if (!query.trim()) {
      setError('Please enter a query')
      setIsStreaming(false)
      return
    }

    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      setError('WebSocket is not connected')
      setIsStreaming(false)
      return
    }

    wsRef.current.send(
      JSON.stringify({
        session_id: sessionId,
        query
      })
    )
  }

  const uploadDocument = async (event) => {
    const file = event.target.files?.[0]
    if (!file) {
      return
    }

    setIngestStatus('Uploading document...')
    const formData = new FormData()
    formData.append('file', file)

    try {
      const response = await fetch(`${backendHttpUrl}/ingest`, {
        method: 'POST',
        body: formData
      })
      const data = await response.json()

      if (data.status === 'accepted') {
        setIngestStatus(`Ingestion started for ${data.filename}. Task ID: ${data.task_id}`)
      } else {
        setIngestStatus(data.message || 'Ingestion failed')
      }
    } catch (e) {
      setIngestStatus(`Ingestion error: ${e.message}`)
    }
  }

  return (
    <main className="container">
      <h1>Real-Time Streaming RAG</h1>

      <section className="card">
        <div className="row">
          <label htmlFor="query">Query</label>
          <span className={`status ${status === 'connected' ? 'ok' : 'warn'}`}>WS: {status}</span>
        </div>

        <textarea
          id="query"
          rows={4}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask a question about your indexed documents..."
        />
        <button onClick={submitQuery} disabled={isStreaming}>
          {isStreaming ? 'Streaming...' : 'Ask'}
        </button>
      </section>

      <section className="card">
        <div className="row">
          <h2>Streaming Answer</h2>
          {metrics?.ttfb_ms ? <span>TTFB: {metrics.ttfb_ms} ms</span> : null}
        </div>
        <pre className="answer">{answer || 'No response yet.'}</pre>
        {metrics?.total_ms ? <p>Total: {metrics.total_ms} ms | Tokens: {metrics.tokens || 0}</p> : null}
        {error ? <p className="error">Error: {error}</p> : null}
      </section>

      <section className="card">
        <h2>Citations</h2>
        {citations.length === 0 ? (
          <p>No citations received yet.</p>
        ) : (
          <ul>
            {citations.map((citation) => (
              <li key={`${citation.source}:${citation.page}`}>
                {citation.source} (page {citation.page}, score {citation.score})
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card">
        <h2>Ingest Document</h2>
        <input type="file" accept=".txt,.md,.pdf" onChange={uploadDocument} />
        <p>{ingestStatus || 'Upload a file to start asynchronous ingestion.'}</p>
      </section>
    </main>
  )
}

createRoot(document.getElementById('root')).render(<App />)
