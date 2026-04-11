import { useEffect, useState } from 'react'
import { fetchStatus } from '../api'

const tabs = [
  { key: 'dashboard', label: 'Dashboard', icon: '◈' },
  { key: 'ml', label: 'Anomaly', icon: '◆' },
  { key: 'logs', label: 'Logs', icon: '▤' },
  { key: 'db', label: 'Data', icon: '▦' },
]

export default function NavBar({ currentPage, setCurrentPage }) {
  const [status, setStatus] = useState({ esp32_status: 'disconnected' })

  useEffect(() => {
    fetchStatus().then(setStatus)
    const interval = setInterval(() => fetchStatus().then(setStatus), 5000)
    return () => clearInterval(interval)
  }, [])

  return (
    <div className="glass-card" style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      padding: '12px 20px'
    }}>
      <div style={{ display: 'flex', gap: '4px' }}>
        {tabs.map(tab => (
          <button
            key={tab.key}
            onClick={() => setCurrentPage(tab.key)}
            style={{
              padding: '10px 18px',
              border: 'none',
              borderRadius: '10px',
              background: currentPage === tab.key ? 'rgba(34, 211, 238, 0.12)' : 'transparent',
              color: currentPage === tab.key ? 'var(--cyan)' : 'var(--slate-400)',
              cursor: 'pointer',
              fontSize: '14px',
              fontWeight: 500,
              transition: 'all 0.2s ease',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              fontFamily: "'DM Sans', sans-serif"
            }}
          >
            <span style={{ 
              color: currentPage === tab.key ? 'var(--cyan)' : 'var(--slate-500)',
              fontSize: '12px'
            }}>{tab.icon}</span>
            {tab.label}
          </button>
        ))}
      </div>
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        fontSize: '13px',
        color: 'var(--slate-400)'
      }}>
        <span className={`status-dot ${status.esp32_status === 'connected' || status.esp32_status === 'ready' ? 'ready' : status.esp32_status === 'idle' ? 'idle' : 'disconnected'}`} />
        <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: '12px' }}>
          {status.esp32_status?.toUpperCase() || 'OFFLINE'}
        </span>
      </div>
    </div>
  )
}