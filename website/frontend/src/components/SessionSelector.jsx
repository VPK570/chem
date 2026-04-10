import { useState } from 'react'
import { useSensor } from '../context/SensorContext'
import { createSession } from '../api'

export default function SessionSelector() {
  const { activeSessions, selectedSession, setSelectedSession, esp32Status } = useSensor()
  const [creating, setCreating] = useState(false)

  const statusDotColor =
    esp32Status === 'connected' || esp32Status === 'active'
      ? 'var(--green)'
      : esp32Status === 'idle' || esp32Status === 'waiting'
        ? 'var(--yellow)'
        : 'var(--red)'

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
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
        <label style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
          Data Source
        </label>
        <button
          onClick={handleNewSession}
          disabled={creating}
          style={{
            padding: '4px 10px',
            fontSize: '12px',
            background: 'var(--blue)',
            color: '#fff',
            border: 'none',
            borderRadius: '4px',
            cursor: creating ? 'not-allowed' : 'pointer',
            opacity: creating ? 0.6 : 1
          }}
        >
          {creating ? 'Creating...' : '+ New Session'}
        </button>
      </div>
      <select
        value={selectedSession || ''}
        onChange={(e) => setSelectedSession(e.target.value || null)}
        style={{
          width: '100%',
          padding: '10px 12px',
          background: 'var(--bg-card)',
          color: 'var(--text-primary)',
          border: '1px solid var(--border)',
          borderRadius: '6px',
          fontSize: '14px',
          cursor: 'pointer',
          outline: 'none'
        }}
      >
        <option value="">
          {'\uD83D\uDD34'} Live Data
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
    </div>
  )
}
