import React, { useState, useEffect } from 'react'
import axios from 'axios'
import ItemsTable from './components/ItemsTable'
import QueryManager from './components/QueryManager'

const API_BASE_URL = '/api'

function App() {
  const [queries, setQueries] = useState([])
  const [activeQueryId, setActiveQueryId] = useState(null)
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  // Load queries on mount
  useEffect(() => {
    loadQueries()
  }, [])

  // Load items when active query changes
  useEffect(() => {
    if (activeQueryId) {
      loadItems(activeQueryId)
    }
  }, [activeQueryId])

  const loadQueries = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/queries`)
      setQueries(response.data)
      if (response.data.length > 0 && !activeQueryId) {
        setActiveQueryId(response.data[0].id)
      }
    } catch (err) {
      setError('Failed to load queries')
      console.error(err)
    }
  }

  const loadItems = async (queryId) => {
    setLoading(true)
    setError(null)
    try {
      const response = await axios.get(`${API_BASE_URL}/queries/${queryId}/items`)
      setItems(response.data)
    } catch (err) {
      setError('Failed to load items')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const createQuery = async (name, keywords) => {
    try {
      await axios.post(`${API_BASE_URL}/queries`, { name, keywords })
      await loadQueries()
    } catch (err) {
      setError('Failed to create query')
      console.error(err)
    }
  }

  const triggerScan = async (queryId) => {
    setLoading(true)
    setError(null)
    try {
      await axios.post(`${API_BASE_URL}/queries/${queryId}/scan`)
      await loadItems(queryId)
    } catch (err) {
      setError('Failed to scan for items')
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  const activeQuery = queries.find(q => q.id === activeQueryId)

  return (
    <div className="tabs-container">
      <div className="tabs-sidebar">
        <h2 style={{ padding: '0 20px 20px', fontSize: '18px' }}>Searches</h2>
        {queries.map(query => (
          <button
            key={query.id}
            className={`tab-button ${query.id === activeQueryId ? 'active' : ''}`}
            onClick={() => setActiveQueryId(query.id)}
          >
            {query.name}
          </button>
        ))}
        <div style={{ padding: '20px' }}>
          <QueryManager onCreateQuery={createQuery} />
        </div>
      </div>

      <div className="tab-content">
        {error && <div className="error">{error}</div>}

        {activeQuery ? (
          <>
            <div className="controls">
              <h1>{activeQuery.name}</h1>
              <button onClick={() => triggerScan(activeQueryId)} disabled={loading}>
                {loading ? 'Scanning...' : 'Scan Now'}
              </button>
              {activeQuery.last_scanned_at && (
                <span style={{ alignSelf: 'center', color: '#7f8c8d' }}>
                  Last scanned: {new Date(activeQuery.last_scanned_at).toLocaleString()}
                </span>
              )}
            </div>

            {loading ? (
              <div className="loading">Loading items...</div>
            ) : (
              <ItemsTable items={items} />
            )}
          </>
        ) : (
          <div className="loading">
            <p>No search queries yet. Create one to get started!</p>
          </div>
        )}
      </div>
    </div>
  )
}

export default App
