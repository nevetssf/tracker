import React, { useState, useEffect, useRef } from 'react'
import axios from 'axios'

function LogViewer() {
  const [logs, setLogs] = useState([])
  const [isExpanded, setIsExpanded] = useState(true)
  const [autoScroll, setAutoScroll] = useState(true)
  const logEndRef = useRef(null)

  useEffect(() => {
    // Poll for logs every 2 seconds
    const interval = setInterval(async () => {
      try {
        const response = await axios.get('/api/logs')
        setLogs(response.data.logs || [])
      } catch (err) {
        // Ignore errors - logs endpoint might not exist yet
      }
    }, 2000)

    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    if (autoScroll && logEndRef.current) {
      logEndRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [logs, autoScroll])

  const getLogStyle = (log) => {
    if (log.includes('ERROR')) return { color: '#e74c3c', fontWeight: 'bold' }
    if (log.includes('WARNING')) return { color: '#f39c12' }
    if (log.includes('✓') || log.includes('SUCCESS')) return { color: '#27ae60' }
    if (log.includes('INFO')) return { color: '#3498db' }
    return { color: '#ecf0f1' }
  }

  return (
    <div style={{
      position: 'fixed',
      bottom: 0,
      left: 0,
      right: 0,
      backgroundColor: '#1e1e1e',
      borderTop: '2px solid #2c3e50',
      zIndex: 1000,
      display: 'flex',
      flexDirection: 'column'
    }}>
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        padding: '10px 20px',
        backgroundColor: '#2c3e50',
        cursor: 'pointer',
        userSelect: 'none'
      }} onClick={() => setIsExpanded(!isExpanded)}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ color: '#ecf0f1', fontWeight: 'bold' }}>
            {isExpanded ? '▼' : '▶'} Backend Logs
          </span>
          <span style={{
            fontSize: '0.8em',
            color: '#95a5a6',
            backgroundColor: '#34495e',
            padding: '2px 8px',
            borderRadius: '10px'
          }}>
            {logs.length} entries
          </span>
        </div>
        <div style={{ display: 'flex', gap: '10px' }}>
          <label
            style={{ color: '#ecf0f1', fontSize: '0.9em', display: 'flex', alignItems: 'center', gap: '5px', cursor: 'pointer' }}
            onClick={(e) => e.stopPropagation()}
          >
            <input
              type="checkbox"
              checked={autoScroll}
              onChange={(e) => {
                e.stopPropagation()
                setAutoScroll(e.target.checked)
              }}
            />
            Auto-scroll
          </label>
          <button
            onClick={async (e) => {
              e.stopPropagation()
              try {
                await axios.delete('/api/logs')
                setLogs([])
              } catch (err) {
                console.error('Failed to clear logs:', err)
              }
            }}
            style={{
              padding: '4px 12px',
              backgroundColor: '#e74c3c',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '0.9em'
            }}
          >
            Clear
          </button>
        </div>
      </div>

      {isExpanded && (
        <div style={{
          height: '300px',
          overflowY: 'auto',
          padding: '10px 20px',
          fontFamily: 'Monaco, Consolas, "Courier New", monospace',
          fontSize: '12px',
          lineHeight: '1.6',
          backgroundColor: '#1e1e1e'
        }}>
          {logs.length === 0 ? (
            <div style={{ color: '#7f8c8d', fontStyle: 'italic' }}>
              Waiting for logs... (Backend logs will appear here)
            </div>
          ) : (
            logs.map((log, index) => (
              <div key={index} style={getLogStyle(log)}>
                {log}
              </div>
            ))
          )}
          <div ref={logEndRef} />
        </div>
      )}
    </div>
  )
}

export default LogViewer
