import { useSensor } from '../context/SensorContext'

export default function SessionSelector() {
  const { activeSessions, selectedSession, setSelectedSession, esp32Status } = useSensor()

  const statusDotColor =
    esp32Status === 'connected' || esp32Status === 'active'
      ? 'var(--green)'
      : esp32Status === 'idle' || esp32Status === 'waiting'
        ? 'var(--yellow)'
        : 'var(--red)'

  return (
    <div>
      <label style={{ fontSize: '13px', color: 'var(--text-secondary)', marginBottom: '6px', display: 'block' }}>
        Data Source
      </label>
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
