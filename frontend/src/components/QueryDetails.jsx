import React, { useState, useEffect } from 'react'

function QueryDetails({ query, onUpdate, onDelete, onScan, loading, scanStatus }) {
  const [isEditing, setIsEditing] = useState(false)
  const [editName, setEditName] = useState(query.name)
  const [editKeywords, setEditKeywords] = useState(query.keywords)

  // Parse marketplace string into checkbox state
  const parseMarketplaces = (marketplaceStr) => {
    const selected = (marketplaceStr || 'ebay').split(',').map(m => m.trim())
    return {
      ebay: selected.includes('ebay'),
      mpb: selected.includes('mpb'),
      keh: selected.includes('keh'),
      camerawest: selected.includes('camerawest'),
      leicamiami: selected.includes('leicamiami'),
      leicaboston: selected.includes('leicaboston'),
      victory: selected.includes('victory'),
      bh: selected.includes('bh'),
      adorama: selected.includes('adorama'),
      usedphotopro: selected.includes('usedphotopro')
    }
  }

  const [editMarketplaces, setEditMarketplaces] = useState(parseMarketplaces(query.marketplace))

  // Reset editing state when query changes
  useEffect(() => {
    setIsEditing(false)
    setEditName(query.name)
    setEditKeywords(query.keywords)
    setEditMarketplaces(parseMarketplaces(query.marketplace))
  }, [query.id])

  const handleSave = () => {
    // Convert checkbox states to comma-separated string
    const selectedMarketplaces = Object.keys(editMarketplaces)
      .filter(key => editMarketplaces[key])
      .join(',')

    onUpdate(query.id, {
      name: editName,
      keywords: editKeywords,
      marketplace: selectedMarketplaces
    })
    setIsEditing(false)
  }

  const handleCancel = () => {
    setEditName(query.name)
    setEditKeywords(query.keywords)
    setEditMarketplaces(parseMarketplaces(query.marketplace))
    setIsEditing(false)
  }

  const handleMarketplaceChange = (marketplace) => {
    setEditMarketplaces(prev => ({
      ...prev,
      [marketplace]: !prev[marketplace]
    }))
  }

  const handleDelete = () => {
    if (window.confirm(`Are you sure you want to delete "${query.name}"?`)) {
      onDelete(query.id)
    }
  }

  return (
    <div style={{
      backgroundColor: '#f8f9fa',
      padding: '20px',
      borderRadius: '8px',
      marginBottom: '20px',
      border: '1px solid #dee2e6'
    }}>
      {isEditing ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '15px' }}>
          <div>
            <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold', color: '#495057' }}>
              Name:
            </label>
            <input
              type="text"
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px'
              }}
            />
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold', color: '#495057' }}>
              Keywords:
            </label>
            <input
              type="text"
              value={editKeywords}
              onChange={(e) => setEditKeywords(e.target.value)}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px'
              }}
            />
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: '8px', fontWeight: 'bold', color: '#495057' }}>
              Marketplaces:
            </label>
            <div style={{
              padding: '12px',
              backgroundColor: '#f8f9fa',
              borderRadius: '4px',
              border: '1px solid #ced4da'
            }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.ebay}
                  onChange={() => handleMarketplaceChange('ebay')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>eBay</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.mpb}
                  onChange={() => handleMarketplaceChange('mpb')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>MPB</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.keh}
                  onChange={() => handleMarketplaceChange('keh')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>KEH</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.camerawest}
                  onChange={() => handleMarketplaceChange('camerawest')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>Camera West</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.leicamiami}
                  onChange={() => handleMarketplaceChange('leicamiami')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>Leica Store Miami</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.leicaboston}
                  onChange={() => handleMarketplaceChange('leicaboston')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>Leica Store Boston</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.victory}
                  onChange={() => handleMarketplaceChange('victory')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>Victory Camera</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.bh}
                  onChange={() => handleMarketplaceChange('bh')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>B&H Photo (Used)</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.adorama}
                  onChange={() => handleMarketplaceChange('adorama')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>Adorama (Used)</span>
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={editMarketplaces.usedphotopro}
                  onChange={() => handleMarketplaceChange('usedphotopro')}
                  style={{ cursor: 'pointer' }}
                />
                <span style={{ fontSize: '14px' }}>UsedPhotoPro</span>
              </label>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              onClick={handleSave}
              style={{
                flex: 1,
                padding: '10px',
                backgroundColor: '#28a745',
                color: 'white',
                border: 'none',
                borderRadius: '4px',
                cursor: 'pointer',
                fontWeight: 'bold'
              }}
            >
              Save Changes
            </button>
            <button
              onClick={handleCancel}
              style={{
                flex: 1,
                padding: '10px',
                backgroundColor: '#6c757d',
                color: 'white',
                border: 'none',
                borderRadius: '4px',
                cursor: 'pointer'
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', marginBottom: '15px' }}>
            <h1 style={{ margin: 0, fontSize: '24px', color: '#212529' }}>{query.name}</h1>
            <div style={{ display: 'flex', gap: '10px' }}>
              <button
                onClick={() => onScan(query.id)}
                disabled={loading}
                style={{
                  padding: '8px 16px',
                  backgroundColor: loading ? '#6c757d' : '#007bff',
                  color: 'white',
                  border: 'none',
                  borderRadius: '4px',
                  cursor: loading ? 'not-allowed' : 'pointer',
                  fontWeight: 'bold'
                }}
              >
                {loading ? 'Scanning...' : 'Scan Now'}
              </button>
              <button
                onClick={() => setIsEditing(true)}
                style={{
                  padding: '8px 16px',
                  backgroundColor: '#ffc107',
                  color: '#212529',
                  border: 'none',
                  borderRadius: '4px',
                  cursor: 'pointer',
                  fontWeight: 'bold'
                }}
              >
                Edit
              </button>
              <button
                onClick={handleDelete}
                style={{
                  padding: '8px 16px',
                  backgroundColor: '#dc3545',
                  color: 'white',
                  border: 'none',
                  borderRadius: '4px',
                  cursor: 'pointer',
                  fontWeight: 'bold'
                }}
              >
                Delete
              </button>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '10px', fontSize: '14px' }}>
            <span style={{ fontWeight: 'bold', color: '#6c757d' }}>Keywords:</span>
            <span style={{ color: '#212529' }}>{query.keywords}</span>

            <span style={{ fontWeight: 'bold', color: '#6c757d' }}>Marketplaces:</span>
            <span style={{ color: '#212529' }}>
              {(query.marketplace || 'ebay').split(',').map(m => m.trim().toUpperCase()).join(', ')}
            </span>

            <span style={{ fontWeight: 'bold', color: '#6c757d' }}>Status:</span>
            <span style={{ color: query.active ? '#28a745' : '#dc3545', fontWeight: 'bold' }}>
              {query.active ? 'Active' : 'Inactive'}
            </span>

            <span style={{ fontWeight: 'bold', color: '#6c757d' }}>Scan Status:</span>
            {loading ? (
              <span style={{ color: '#0c5460', fontWeight: 'bold', display: 'flex', alignItems: 'center', gap: '8px' }}>
                <div style={{
                  border: '2px solid #bee5eb',
                  borderTop: '2px solid #0c5460',
                  borderRadius: '50%',
                  width: '14px',
                  height: '14px',
                  animation: 'spin 1s linear infinite'
                }}></div>
                {scanStatus || 'Scanning marketplaces...'}
              </span>
            ) : query.last_scanned_at ? (
              <span style={{ color: '#28a745', fontWeight: 'bold' }}>
                {(() => {
                  const date = new Date(query.last_scanned_at)
                  const year = date.getFullYear()
                  const month = String(date.getMonth() + 1).padStart(2, '0')
                  const day = String(date.getDate()).padStart(2, '0')
                  const hours = String(date.getHours()).padStart(2, '0')
                  const minutes = String(date.getMinutes()).padStart(2, '0')
                  const seconds = String(date.getSeconds()).padStart(2, '0')
                  return `Scan completed ${year}/${month}/${day} at ${hours}:${minutes}:${seconds}`
                })()}
              </span>
            ) : (
              <span style={{ color: '#6c757d', fontStyle: 'italic' }}>
                Not yet scanned
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

export default QueryDetails
