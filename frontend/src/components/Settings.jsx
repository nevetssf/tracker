import React, { useState, useEffect } from 'react'
import axios from 'axios'

const API_BASE_URL = '/api'

function Settings({ onClose }) {
  const [settings, setSettings] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [successMessage, setSuccessMessage] = useState(null)

  const [scanHour, setScanHour] = useState(9)
  const [scanMinute, setScanMinute] = useState(0)
  const [autoScanEnabled, setAutoScanEnabled] = useState(true)

  const [ebayAppId, setEbayAppId] = useState('')
  const [ebayCertId, setEbayCertId] = useState('')
  const [ebayDevId, setEbayDevId] = useState('')

  const [fmUsername, setFmUsername] = useState('')
  const [fmPassword, setFmPassword] = useState('')

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordError, setPasswordError] = useState(null)
  const [passwordSuccess, setPasswordSuccess] = useState(null)

  useEffect(() => {
    loadSettings()
  }, [])

  const loadSettings = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/settings`)
      setSettings(response.data)
      setScanHour(response.data.scan_schedule_hour)
      setScanMinute(response.data.scan_schedule_minute)
      setAutoScanEnabled(response.data.auto_scan_enabled)
      setEbayAppId(response.data.ebay_app_id || '')
      setEbayCertId(response.data.ebay_cert_id || '')
      setEbayDevId(response.data.ebay_dev_id || '')
      setFmUsername(response.data.fm_username || '')
      setFmPassword('')  // Don't load password from server
      setLoading(false)
    } catch (err) {
      setError('Failed to load settings')
      setLoading(false)
      console.error(err)
    }
  }

  const handleSave = async () => {
    setSaving(true)
    setError(null)
    setSuccessMessage(null)

    try {
      await axios.put(`${API_BASE_URL}/settings`, {
        scan_schedule_hour: parseInt(scanHour),
        scan_schedule_minute: parseInt(scanMinute),
        auto_scan_enabled: autoScanEnabled,
        ebay_app_id: ebayAppId || null,
        ebay_cert_id: ebayCertId || null,
        ebay_dev_id: ebayDevId || null,
        fm_username: fmUsername || null,
        fm_password: fmPassword || null
      })

      setSuccessMessage('Settings saved successfully!')
      setTimeout(() => setSuccessMessage(null), 3000)
      await loadSettings()
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Failed to save settings'
      setError(errorMsg)
      console.error('Save settings error:', err)
    } finally {
      setSaving(false)
    }
  }

  const handleChangePassword = async () => {
    setPasswordError(null)
    setPasswordSuccess(null)

    if (!currentPassword || !newPassword || !confirmPassword) {
      setPasswordError('All password fields are required')
      return
    }

    if (newPassword !== confirmPassword) {
      setPasswordError('New passwords do not match')
      return
    }

    if (newPassword.length < 6) {
      setPasswordError('New password must be at least 6 characters')
      return
    }

    try {
      await axios.put(`${API_BASE_URL}/auth/password`, {
        current_password: currentPassword,
        new_password: newPassword
      })

      setPasswordSuccess('Password changed successfully!')
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setTimeout(() => setPasswordSuccess(null), 3000)
    } catch (err) {
      const errorMsg = err.response?.data?.detail || 'Failed to change password'
      setPasswordError(errorMsg)
      console.error('Change password error:', err)
    }
  }

  const handleLogout = () => {
    localStorage.removeItem('token')
    window.location.reload()
  }

  if (loading) {
    return (
      <div style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        backgroundColor: 'rgba(0,0,0,0.5)',
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        zIndex: 10000
      }}>
        <div style={{
          backgroundColor: 'white',
          padding: '40px',
          borderRadius: '8px',
          maxWidth: '600px',
          width: '90%'
        }}>
          Loading settings...
        </div>
      </div>
    )
  }

  return (
    <div style={{
      position: 'fixed',
      top: 0,
      left: 0,
      right: 0,
      bottom: 0,
      backgroundColor: 'rgba(0,0,0,0.5)',
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      zIndex: 10000
    }}>
      <div style={{
        backgroundColor: 'white',
        padding: '30px',
        borderRadius: '8px',
        maxWidth: '600px',
        width: '90%',
        maxHeight: '90vh',
        overflow: 'auto'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '25px' }}>
          <h2 style={{ margin: 0, fontSize: '24px', color: '#212529' }}>Settings</h2>
          <button
            onClick={onClose}
            style={{
              background: 'none',
              border: 'none',
              fontSize: '24px',
              cursor: 'pointer',
              color: '#6c757d'
            }}
          >
            ×
          </button>
        </div>

        {error && (
          <div style={{
            padding: '12px',
            backgroundColor: '#f8d7da',
            color: '#721c24',
            border: '1px solid #f5c6cb',
            borderRadius: '4px',
            marginBottom: '20px',
            fontSize: '14px'
          }}>
            {error}
          </div>
        )}

        {successMessage && (
          <div style={{
            padding: '12px',
            backgroundColor: '#d4edda',
            color: '#155724',
            border: '1px solid #c3e6cb',
            borderRadius: '4px',
            marginBottom: '20px',
            fontSize: '14px'
          }}>
            ✓ {successMessage}
          </div>
        )}

        <div style={{ marginBottom: '30px' }}>
          <h3 style={{ fontSize: '18px', marginBottom: '15px', color: '#212529' }}>Scan Schedule</h3>

          <div style={{ marginBottom: '15px' }}>
            <label style={{
              display: 'flex',
              alignItems: 'center',
              cursor: 'pointer',
              fontSize: '14px',
              fontWeight: '500',
              color: '#212529'
            }}>
              <input
                type="checkbox"
                checked={autoScanEnabled}
                onChange={(e) => setAutoScanEnabled(e.target.checked)}
                style={{
                  width: '18px',
                  height: '18px',
                  marginRight: '10px',
                  cursor: 'pointer'
                }}
              />
              Enable Automatic Scanning
            </label>
            <div style={{ fontSize: '12px', color: '#6c757d', marginTop: '5px', marginLeft: '28px' }}>
              When enabled, scans will run automatically at the scheduled time
            </div>
          </div>

          <div style={{ marginBottom: '15px', opacity: autoScanEnabled ? 1 : 0.5 }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '14px'
            }}>
              Hour (0-23)
            </label>
            <input
              type="number"
              min="0"
              max="23"
              value={scanHour}
              onChange={(e) => setScanHour(e.target.value)}
              disabled={!autoScanEnabled}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <div style={{ marginBottom: '15px', opacity: autoScanEnabled ? 1 : 0.5 }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '14px'
            }}>
              Minute (0-59)
            </label>
            <input
              type="number"
              min="0"
              max="59"
              value={scanMinute}
              onChange={(e) => setScanMinute(e.target.value)}
              disabled={!autoScanEnabled}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <div style={{ fontSize: '13px', color: '#6c757d', marginTop: '10px' }}>
            {autoScanEnabled
              ? `Daily scan at ${String(scanHour).padStart(2, '0')}:${String(scanMinute).padStart(2, '0')}`
              : 'Automatic scanning is disabled'}
          </div>
        </div>

        <div style={{ marginBottom: '30px' }}>
          <h3 style={{ fontSize: '18px', marginBottom: '15px', color: '#212529' }}>eBay API Credentials</h3>
          <div style={{ fontSize: '13px', color: '#6c757d', marginBottom: '15px' }}>
            Get your credentials from the <a href="https://developer.ebay.com/my/keys" target="_blank" rel="noopener noreferrer" style={{ color: '#007bff' }}>eBay Developer Portal</a>
          </div>

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              App ID (Client ID)
            </label>
            <input
              type="text"
              value={ebayAppId}
              onChange={(e) => setEbayAppId(e.target.value)}
              placeholder="Enter your eBay App ID"
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box',
                fontFamily: 'monospace'
              }}
            />
          </div>

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              Cert ID (Client Secret)
            </label>
            <input
              type="password"
              value={ebayCertId}
              onChange={(e) => setEbayCertId(e.target.value)}
              placeholder="Enter your eBay Cert ID"
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box',
                fontFamily: 'monospace'
              }}
            />
          </div>

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              Dev ID
            </label>
            <input
              type="password"
              value={ebayDevId}
              onChange={(e) => setEbayDevId(e.target.value)}
              placeholder="Enter your eBay Dev ID"
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box',
                fontFamily: 'monospace'
              }}
            />
          </div>

          <div style={{ fontSize: '13px', color: '#6c757d', marginTop: '10px' }}>
            Status: {settings?.ebay_app_id ? '✓ Configured' : '✗ Not configured'}
          </div>
        </div>

        <div style={{ marginBottom: '30px' }}>
          <h3 style={{ fontSize: '18px', marginBottom: '15px', color: '#212529' }}>Fred Miranda Login</h3>
          <div style={{ fontSize: '13px', color: '#6c757d', marginBottom: '15px' }}>
            Enter your Fred Miranda forum credentials to access Buy & Sell listings
          </div>

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              Username
            </label>
            <input
              type="text"
              value={fmUsername}
              onChange={(e) => setFmUsername(e.target.value)}
              placeholder="Your Fred Miranda username"
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              Password
            </label>
            <input
              type="password"
              value={fmPassword}
              onChange={(e) => setFmPassword(e.target.value)}
              placeholder="Your Fred Miranda password"
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <div style={{ fontSize: '13px', color: '#6c757d', marginTop: '10px' }}>
            Status: {settings?.fm_username ? '✓ Configured' : '✗ Not configured'}
          </div>
        </div>

        <div style={{ marginBottom: '30px' }}>
          <h3 style={{ fontSize: '18px', marginBottom: '15px', color: '#212529' }}>Change Password</h3>

          {passwordError && (
            <div style={{
              padding: '10px',
              backgroundColor: '#f8d7da',
              color: '#721c24',
              border: '1px solid #f5c6cb',
              borderRadius: '4px',
              marginBottom: '15px',
              fontSize: '13px'
            }}>
              {passwordError}
            </div>
          )}

          {passwordSuccess && (
            <div style={{
              padding: '10px',
              backgroundColor: '#d4edda',
              color: '#155724',
              border: '1px solid #c3e6cb',
              borderRadius: '4px',
              marginBottom: '15px',
              fontSize: '13px'
            }}>
              ✓ {passwordSuccess}
            </div>
          )}

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              Current Password
            </label>
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              New Password
            </label>
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <div style={{ marginBottom: '12px' }}>
            <label style={{
              display: 'block',
              marginBottom: '6px',
              fontWeight: '500',
              color: '#212529',
              fontSize: '13px'
            }}>
              Confirm New Password
            </label>
            <input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <button
            onClick={handleChangePassword}
            style={{
              padding: '10px 16px',
              backgroundColor: '#28a745',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontWeight: 'bold',
              fontSize: '13px'
            }}
          >
            Change Password
          </button>
        </div>

        <div style={{ display: 'flex', gap: '10px', marginTop: '25px' }}>
          <button
            onClick={handleSave}
            disabled={saving}
            style={{
              flex: 1,
              padding: '12px',
              backgroundColor: '#007bff',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: saving ? 'not-allowed' : 'pointer',
              fontWeight: 'bold',
              fontSize: '14px',
              opacity: saving ? 0.7 : 1
            }}
          >
            {saving ? 'Saving...' : 'Save Settings'}
          </button>

          <button
            onClick={handleLogout}
            style={{
              padding: '12px 20px',
              backgroundColor: '#dc3545',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontWeight: 'bold',
              fontSize: '14px'
            }}
          >
            Logout
          </button>
        </div>
      </div>
    </div>
  )
}

export default Settings
