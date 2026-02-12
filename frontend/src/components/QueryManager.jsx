import React, { useState } from 'react'

function QueryManager({ onCreateQuery }) {
  const [isAdding, setIsAdding] = useState(false)
  const [name, setName] = useState('')
  const [keywords, setKeywords] = useState('')
  const [marketplaces, setMarketplaces] = useState({
    ebay: true,
    mpb: true,
    keh: true,
    camerawest: true,
    leicamiami: true,
    leicaboston: true,
    victory: true,
    bh: true,
    adorama: true,
    usedphotopro: true
  })

  const handleSubmit = (e) => {
    e.preventDefault()
    // Convert checkbox states to comma-separated string
    const selectedMarketplaces = Object.keys(marketplaces)
      .filter(key => marketplaces[key])
      .join(',')

    if (name && keywords && selectedMarketplaces) {
      onCreateQuery(name, keywords, selectedMarketplaces)
      setName('')
      setKeywords('')
      setMarketplaces({ ebay: true, mpb: true, keh: true, camerawest: true, leicamiami: true, leicaboston: true, victory: true, bh: true, adorama: true, usedphotopro: true })
      setIsAdding(false)
    }
  }

  const handleMarketplaceChange = (marketplace) => {
    setMarketplaces(prev => ({
      ...prev,
      [marketplace]: !prev[marketplace]
    }))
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
      <div style={{
        padding: '12px',
        backgroundColor: '#f8f9fa',
        borderRadius: '4px',
        border: '1px solid #dee2e6'
      }}>
        <div style={{
          marginBottom: '10px',
          fontWeight: 'bold',
          fontSize: '13px',
          color: '#212529',
          textTransform: 'uppercase',
          letterSpacing: '0.5px'
        }}>
          Marketplaces:
        </div>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.ebay}
            onChange={() => handleMarketplaceChange('ebay')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>eBay</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.mpb}
            onChange={() => handleMarketplaceChange('mpb')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>MPB</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.keh}
            onChange={() => handleMarketplaceChange('keh')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>KEH</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.camerawest}
            onChange={() => handleMarketplaceChange('camerawest')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>Camera West</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.leicamiami}
            onChange={() => handleMarketplaceChange('leicamiami')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>Leica Store Miami</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.leicaboston}
            onChange={() => handleMarketplaceChange('leicaboston')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>Leica Store Boston</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.victory}
            onChange={() => handleMarketplaceChange('victory')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>Victory Camera</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.bh}
            onChange={() => handleMarketplaceChange('bh')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>B&H Photo (Used)</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          marginBottom: '8px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.adorama}
            onChange={() => handleMarketplaceChange('adorama')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>Adorama (Used)</span>
        </label>
        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          cursor: 'pointer',
          padding: '4px'
        }}>
          <input
            type="checkbox"
            checked={marketplaces.usedphotopro}
            onChange={() => handleMarketplaceChange('usedphotopro')}
            style={{
              cursor: 'pointer',
              width: '16px',
              height: '16px'
            }}
          />
          <span style={{
            fontSize: '14px',
            color: '#212529',
            fontWeight: '500'
          }}>UsedPhotoPro</span>
        </label>
      </div>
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
