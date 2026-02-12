import React, { useState } from 'react'
import axios from 'axios'

const API_BASE_URL = '/api'

function Login({ onLoginSuccess, authRequired }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  // If no users exist (authRequired = false), start in registration mode
  const [isRegistering, setIsRegistering] = useState(!authRequired)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    setLoading(true)

    try {
      const endpoint = isRegistering ? '/auth/register' : '/auth/login'
      const response = await axios.post(`${API_BASE_URL}${endpoint}`, {
        username,
        password
      })

      if (isRegistering) {
        // After registration, log in automatically
        const loginResponse = await axios.post(`${API_BASE_URL}/auth/login`, {
          username,
          password
        })
        localStorage.setItem('token', loginResponse.data.access_token)
        onLoginSuccess()
      } else {
        // Login successful, store token
        localStorage.setItem('token', response.data.access_token)
        onLoginSuccess()
      }
    } catch (err) {
      const errorMsg = err.response?.data?.detail || (isRegistering ? 'Registration failed' : 'Login failed')
      setError(errorMsg)
      console.error('Auth error:', err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      display: 'flex',
      justifyContent: 'center',
      alignItems: 'center',
      minHeight: '100vh',
      backgroundColor: '#f5f5f5'
    }}>
      <div style={{
        backgroundColor: 'white',
        padding: '40px',
        borderRadius: '8px',
        boxShadow: '0 2px 10px rgba(0,0,0,0.1)',
        width: '100%',
        maxWidth: '400px'
      }}>
        <h1 style={{ marginBottom: '10px', textAlign: 'center', color: '#212529' }}>
          Price Tracker
        </h1>

        {!authRequired && (
          <p style={{
            textAlign: 'center',
            color: '#6c757d',
            fontSize: '14px',
            marginBottom: '20px'
          }}>
            Create your admin account to get started
          </p>
        )}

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

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: '20px' }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontWeight: '500',
              color: '#212529'
            }}>
              Username
            </label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              style={{
                width: '100%',
                padding: '10px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
              autoFocus
            />
          </div>

          <div style={{ marginBottom: '25px' }}>
            <label style={{
              display: 'block',
              marginBottom: '8px',
              fontWeight: '500',
              color: '#212529'
            }}>
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              style={{
                width: '100%',
                padding: '10px',
                border: '1px solid #ced4da',
                borderRadius: '4px',
                fontSize: '14px',
                boxSizing: 'border-box'
              }}
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            style={{
              width: '100%',
              padding: '12px',
              backgroundColor: '#007bff',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              fontSize: '16px',
              fontWeight: 'bold',
              cursor: loading ? 'not-allowed' : 'pointer',
              opacity: loading ? 0.7 : 1
            }}
          >
            {loading ? 'Please wait...' : (isRegistering ? 'Register' : 'Login')}
          </button>

          {authRequired && (
            <div style={{
              marginTop: '20px',
              textAlign: 'center',
              fontSize: '14px',
              color: '#6c757d'
            }}>
              <button
                type="button"
                onClick={() => {
                  setIsRegistering(!isRegistering)
                  setError(null)
                }}
                style={{
                  background: 'none',
                  border: 'none',
                  color: '#007bff',
                  cursor: 'pointer',
                  textDecoration: 'underline',
                  fontSize: '14px'
                }}
              >
                {isRegistering ? 'Already have an account? Login' : 'Need to create an account? Register'}
              </button>
            </div>
          )}
        </form>
      </div>
    </div>
  )
}

export default Login
