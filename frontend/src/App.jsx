import React, { useState, useEffect } from 'react'
import axios from 'axios'
import ItemsTable from './components/ItemsTable'
import QueryManager from './components/QueryManager'
import QueryDetails from './components/QueryDetails'
import LogViewer from './components/LogViewer'
import Login from './components/Login'
import Settings from './components/Settings'
import {
  DndContext,
  closestCenter,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'

const API_BASE_URL = '/api'

// Add axios interceptor to include auth token in requests
axios.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
}, (error) => {
  return Promise.reject(error)
})

// Sortable query item component for drag and drop
function SortableQueryItem({ query, isActive, onClick }) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: query.id })

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  }

  return (
    <div ref={setNodeRef} style={style} {...attributes}>
      <button
        className={`tab-button ${isActive ? 'active' : ''}`}
        onClick={onClick}
        style={{
          width: '100%',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'flex-start'
        }}
      >
        <span
          {...listeners}
          style={{
            marginRight: '8px',
            cursor: 'grab',
            padding: '0 4px',
            userSelect: 'none'
          }}
        >
          ⋮⋮
        </span>
        <span style={{ flex: 1, textAlign: 'left' }}>{query.name}</span>
      </button>
    </div>
  )
}

function App() {
  const [queries, setQueries] = useState([])
  const [activeQueryId, setActiveQueryId] = useState(null)
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [successMessage, setSuccessMessage] = useState(null)
  const [backendAvailable, setBackendAvailable] = useState(true)
  const [authRequired, setAuthRequired] = useState(null) // null = checking, true/false = determined
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [scanStatus, setScanStatus] = useState(null) // Current scan status message

  // Drag and drop sensors
  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  )

  // Handle drag end to reorder queries
  const handleDragEnd = async (event) => {
    const { active, over } = event

    if (active.id !== over.id) {
      const oldIndex = queries.findIndex((q) => q.id === active.id)
      const newIndex = queries.findIndex((q) => q.id === over.id)

      const newQueries = arrayMove(queries, oldIndex, newIndex)
      setQueries(newQueries)

      // Send new order to backend
      try {
        const queryIds = newQueries.map(q => q.id)
        await axios.put(`${API_BASE_URL}/queries/reorder`, queryIds)
      } catch (err) {
        console.error('Failed to reorder queries:', err)
        // Revert on error
        loadQueries()
      }
    }
  }

  // Check backend health
  const checkBackendHealth = async () => {
    try {
      await axios.get(`${API_BASE_URL}/`, { timeout: 5000 })
      setBackendAvailable(true)
    } catch (err) {
      setBackendAvailable(false)
    }
  }

  // Check if authentication is required
  const checkAuthRequired = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/auth/check`)
      setAuthRequired(response.data.auth_required)

      // Check if user has a valid token
      const token = localStorage.getItem('token')
      if (token) {
        // Verify token is valid by trying to get current user
        try {
          await axios.get(`${API_BASE_URL}/auth/me`)
          setIsAuthenticated(true)
        } catch {
          // Token invalid, remove it
          localStorage.removeItem('token')
          setIsAuthenticated(false)
        }
      } else {
        // No token - user must register or login
        setIsAuthenticated(false)
      }
    } catch (err) {
      console.error('Failed to check auth status:', err)
      setAuthRequired(false)
      setIsAuthenticated(false)
    }
  }

  const handleLoginSuccess = () => {
    setIsAuthenticated(true)
    checkAuthRequired()
  }

  // Check auth and load queries on mount
  useEffect(() => {
    const init = async () => {
      await checkAuthRequired()
      await checkBackendHealth()
    }
    init()

    // Check backend health every 30 seconds
    const healthInterval = setInterval(checkBackendHealth, 30000)
    return () => clearInterval(healthInterval)
  }, [])

  // Load queries when authenticated
  useEffect(() => {
    if (isAuthenticated) {
      loadQueries()
    }
  }, [isAuthenticated])

  // Load items when active query changes
  useEffect(() => {
    if (activeQueryId) {
      loadItems(activeQueryId)
      // Clear messages when switching queries
      setError(null)
      setSuccessMessage(null)
    }
  }, [activeQueryId])

  const loadQueries = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/queries`)
      setQueries(response.data)
      if (response.data.length > 0 && !activeQueryId) {
        setActiveQueryId(response.data[0].id)
      }
      setBackendAvailable(true)
    } catch (err) {
      setError('Failed to load queries')
      setBackendAvailable(false)
      console.error(err)
    }
  }

  const loadItems = async (queryId, silent = false) => {
    if (!silent) {
      setLoading(true)
      setError(null)
    }
    try {
      const response = await axios.get(`${API_BASE_URL}/queries/${queryId}/items`)
      setItems(response.data)
      setBackendAvailable(true)
    } catch (err) {
      if (!silent) {
        setError('Failed to load items')
      }
      setBackendAvailable(false)
      console.error(err)
    } finally {
      if (!silent) {
        setLoading(false)
      }
    }
  }

  const createQuery = async (name, keywords, marketplace) => {
    try {
      await axios.post(`${API_BASE_URL}/queries`, { name, keywords, marketplace })
      await loadQueries()
      setError(null)
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Failed to create query'
      setError(errorMsg)
      console.error('Create query error:', err)
    }
  }

  const updateQuery = async (queryId, updates) => {
    try {
      // Clear items table since search criteria changed
      setItems([])

      await axios.put(`${API_BASE_URL}/queries/${queryId}`, updates)
      await loadQueries()
      setError(null)
      setSuccessMessage('Search updated successfully! Run a scan to get new results.')
      setTimeout(() => setSuccessMessage(null), 3000)
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Failed to update query'
      setError(errorMsg)
      console.error('Update query error:', err)
    }
  }

  const deleteQuery = async (queryId) => {
    try {
      await axios.delete(`${API_BASE_URL}/queries/${queryId}`)
      await loadQueries()
      // If we deleted the active query, switch to first available
      if (queryId === activeQueryId) {
        const remaining = queries.filter(q => q.id !== queryId)
        setActiveQueryId(remaining.length > 0 ? remaining[0].id : null)
      }
      setError(null)
      setSuccessMessage('Search deleted successfully!')
      setTimeout(() => setSuccessMessage(null), 3000)
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Failed to delete query'
      setError(errorMsg)
      console.error('Delete query error:', err)
    }
  }

  const triggerScan = async (queryId) => {
    setLoading(true)
    setError(null)
    setScanStatus('Starting scan...')

    // Parse logs to extract current marketplace being scanned
    const parseScanStatus = async () => {
      try {
        const response = await axios.get(`${API_BASE_URL}/logs`)
        const logs = response.data.logs || []

        // Look for recent scan-related logs (last 10 entries)
        const recentLogs = logs.slice(-10)

        // Find "Scanning {MARKETPLACE}" messages
        for (let i = recentLogs.length - 1; i >= 0; i--) {
          const log = recentLogs[i]

          // Match "Scanning EBAY for:" pattern
          const scanMatch = log.match(/Scanning (EBAY|MPB|KEH) for:/i)
          if (scanMatch) {
            setScanStatus(`Scanning ${scanMatch[1]}...`)
            return
          }

          // Match "✓ Found X items from MARKETPLACE" pattern
          const foundMatch = log.match(/✓ Found (\d+) items from (EBAY|MPB|KEH)/i)
          if (foundMatch) {
            setScanStatus(`Found ${foundMatch[1]} items on ${foundMatch[2]}`)
            return
          }
        }
      } catch (err) {
        console.error('Error parsing scan status:', err)
      }
    }

    // Start polling for items and status during scan
    const pollInterval = setInterval(() => {
      loadItems(queryId, true)
      parseScanStatus()
    }, 1500)

    try {
      // Start the scan (this will take a while)
      await axios.post(`${API_BASE_URL}/queries/${queryId}/scan`)

      // Final refresh after scan completes
      await loadItems(queryId, true)
      await loadQueries() // Refresh to update last_scanned_at

      // Give React time to process state updates before clearing loading
      // This ensures query.last_scanned_at is updated before we show it
      await new Promise(resolve => setTimeout(resolve, 100))
    } catch (err) {
      setError('Failed to scan for items')
      console.error(err)
    } finally {
      // Stop polling and clear loading state
      clearInterval(pollInterval)
      setScanStatus(null) // Clear scan status
      setLoading(false)
    }
  }

  const deleteItem = async (itemId) => {
    try {
      await axios.delete(`${API_BASE_URL}/items/${itemId}`)
      await loadItems(activeQueryId) // Reload items after deletion
      setError(null)
      setSuccessMessage('Item deleted successfully!')
      setTimeout(() => setSuccessMessage(null), 3000)
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Failed to delete item'
      setError(errorMsg)
      console.error('Delete item error:', err)
    }
  }

  const activeQuery = queries.find(q => q.id === activeQueryId)

  // Show login/register page if user is not authenticated
  if (authRequired === null) {
    // Still checking auth status
    return (
      <div style={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        minHeight: '100vh',
        fontSize: '18px',
        color: '#6c757d'
      }}>
        Loading...
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Login onLoginSuccess={handleLoginSuccess} authRequired={authRequired} />
  }

  return (
    <>
      {showSettings && <Settings onClose={() => setShowSettings(false)} />}

      {!backendAvailable && (
        <div style={{
          position: 'fixed',
          top: 0,
          left: 0,
          right: 0,
          padding: '12px 20px',
          backgroundColor: '#f8d7da',
          color: '#721c24',
          border: '1px solid #f5c6cb',
          fontWeight: 'bold',
          textAlign: 'center',
          zIndex: 9999,
          fontSize: '14px'
        }}>
          ⚠️ Backend is unavailable. Please check if the server is running.
        </div>
      )}
      <div className="tabs-container" style={{ marginTop: backendAvailable ? 0 : '45px' }}>
        <div className="tabs-sidebar">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0 20px 20px' }}>
          <h2 style={{ margin: 0, fontSize: '18px' }}>Searches</h2>
          {authRequired && (
            <button
              onClick={() => setShowSettings(true)}
              style={{
                padding: '6px 12px',
                backgroundColor: '#6c757d',
                color: 'white',
                border: 'none',
                borderRadius: '4px',
                cursor: 'pointer',
                fontSize: '12px',
                fontWeight: 'bold'
              }}
              title="Settings"
            >
              ⚙️
            </button>
          )}
        </div>
        <DndContext
          sensors={sensors}
          collisionDetection={closestCenter}
          onDragEnd={handleDragEnd}
        >
          <SortableContext
            items={queries.map(q => q.id)}
            strategy={verticalListSortingStrategy}
          >
            {queries.map(query => (
              <SortableQueryItem
                key={query.id}
                query={query}
                isActive={query.id === activeQueryId}
                onClick={() => setActiveQueryId(query.id)}
              />
            ))}
          </SortableContext>
        </DndContext>
        <div style={{ padding: '20px' }}>
          <QueryManager onCreateQuery={createQuery} />
        </div>
      </div>

      <div className="tab-content" style={{ paddingBottom: '320px' }}>
        {error && <div className="error">{error}</div>}
        {successMessage && (
          <div style={{
            padding: '12px 20px',
            backgroundColor: '#d4edda',
            color: '#155724',
            border: '1px solid #c3e6cb',
            borderRadius: '4px',
            marginBottom: '15px',
            fontWeight: 'bold'
          }}>
            ✓ {successMessage}
          </div>
        )}

        {activeQuery ? (
          <>
            <QueryDetails
              query={activeQuery}
              onUpdate={updateQuery}
              onDelete={deleteQuery}
              onScan={triggerScan}
              loading={loading}
              scanStatus={scanStatus}
            />

            <ItemsTable items={items} onDeleteItem={deleteItem} />
          </>
        ) : (
          <div className="loading">
            <p>No search queries yet. Create one to get started!</p>
          </div>
        )}
      </div>

      <LogViewer />
      </div>
    </>
  )
}

export default App
