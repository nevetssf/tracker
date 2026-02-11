import React, { useState } from 'react'

function QueryManager({ onCreateQuery }) {
  const [isAdding, setIsAdding] = useState(false)
  const [name, setName] = useState('')
  const [keywords, setKeywords] = useState('')

  const handleSubmit = (e) => {
    e.preventDefault()
    if (name && keywords) {
      onCreateQuery(name, keywords)
      setName('')
      setKeywords('')
      setIsAdding(false)
    }
  }

  if (!isAdding) {
    return (
      <button onClick={() => setIsAdding(true)} style={{ width: '100%' }}>
        + Add Search
      </button>
    )
  }

  return (
    <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
      <input
        type="text"
        placeholder="Name (e.g., Nikon 85mm)"
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
      />
      <input
        type="text"
        placeholder="Keywords"
        value={keywords}
        onChange={(e) => setKeywords(e.target.value)}
        required
      />
      <div style={{ display: 'flex', gap: '5px' }}>
        <button type="submit" style={{ flex: 1 }}>Add</button>
        <button type="button" onClick={() => setIsAdding(false)} style={{ flex: 1 }}>
          Cancel
        </button>
      </div>
    </form>
  )
}

export default QueryManager
