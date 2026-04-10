import { useEffect, useState } from 'react'
import { fetchStatus } from '../api'

const tabs = [
  { key: 'dashboard', label: 'Dashboard', icon: '🏠' },
  { key: 'ml', label: 'ML', icon: '🤖' },
  { key: 'logs', label: 'Logs', icon: '📋' },
  { key: 'db', label: 'Database', icon: '🗄️' },
]

export default function NavBar({ currentPage, setCurrentPage }) {
  const [status, setStatus] = useState({ esp32_status: 'disconnected' })

  useEffect(() => {
    fetchStatus().then(setStatus)
    const interval = setInterval(() => fetchStatus().then(setStatus), 5000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '8px 16px',
      background: 'var(--bg-card)',
      borderRadius: '8px',
      border: '1px solid var(--border)'
    }}>
      <div style={{ display: 'flex', gap: '4px' }}>
        {tabs.map(tab => (
          <button
            key={tab.key}
            onClick={() => setCurrentPage(tab.key)}
            style={{
              padding: '8px 16px',
              border: 'none',
              borderRadius: '6px',
              background: currentPage === tab.key ? 'rgba(88, 166, 255, 0.15)' : 'transparent',
              color: currentPage === tab.key ? 'var(--blue)' : 'var(--text-secondary)',
              cursor: 'pointer',
              fontSize: '14px',
              fontWeight: 500,
              transition: 'all 0.2s',
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
          >
            <span>{tab.icon}</span>
            {tab.label}
          </button>
        ))}
      </div>
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '8px',
        fontSize: '13px',
        color: 'var(--text-secondary)'
      }}>
        <span style={{
          width: '8px',
          height: '8px',
          borderRadius: '50%',
          background: status.esp32_status === 'connected' ? 'var(--green)' : status.esp32_status === 'idle' ? 'var(--yellow)' : 'var(--red)'
        }} />
        ESP32: {status.esp32_status}
      </div>
    </div>
  )
}