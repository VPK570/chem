import { useState } from 'react'
import { useSensor } from '../context/SensorContext'
import { createSession } from '../api'

export default function SessionSelector() {
  const { activeSessions, selectedSession, setSelectedSession, esp32Status } = useSensor()
  const [creating, setCreating] = useState(false)

  const getStatusClass = () => {
    if (esp32Status === 'connected' || esp32Status === 'active' || esp32Status === 'ready') return 'ready'
    if (esp32Status === 'idle' || esp32Status === 'waiting') return 'idle'
    return 'disconnected'
  }

  const handleNewSession = async () => {
    setCreating(true)
    try {
      const result = await createSession()
      setSelectedSession(result.session_id)
    } catch (e) {
      console.error('Failed to create session:', e)
    } finally {
      setCreating(false)
    }
  }

  return (
    <div className="glass-card" style={{ padding: '16px 18px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
        <label style={{ 
          fontSize: '13px', 
          color: 'var(--slate-400)',
          fontFamily: "'DM Sans', sans-serif",
          fontWeight: 500,
          textTransform: 'uppercase',
          letterSpacing: '0.5px'
        }}>
          Data Source
        </label>
        <span className={`status-dot ${getStatusClass()}`} style={{ width: '8px', height: '8px' }} />
      </div>
      <div style={{ display: 'flex', gap: '12px' }}>
        <select
          value={selectedSession || ''}
          onChange={(e) => setSelectedSession(e.target.value || null)}
          className="glass-input"
          style={{
            flex: 1,
            cursor: 'pointer',
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: '13px'
          }}
        >
          <option value="">
            ◉ Live Data
          </option>
          {activeSessions.map(session => {
            const id = typeof session === 'string' ? session : session.id || session.session_id
            const label = typeof session === 'string' ? session : session.label || session.name || id
            return (
              <option key={id} value={id}>
                {id} — {label}
              </option>
            )
          })}
        </select>
        <button
          onClick={handleNewSession}
          disabled={creating}
          className="glass-button"
          style={{
            padding: '10px 16px',
            fontSize: '13px',
            whiteSpace: 'nowrap'
          }}
        >
          {creating ? 'Creating...' : '+ New'}
        </button>
      </div>
    </div>
  )
}