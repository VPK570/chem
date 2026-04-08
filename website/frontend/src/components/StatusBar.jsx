import { useSensor } from '../context/SensorContext'

export default function StatusBar() {
  const { esp32Status, activeSessionId, lastSeenMs, isConnected } = useSensor()

  const statusColor =
    esp32Status === 'connected' || esp32Status === 'active'
      ? 'var(--green)'
      : esp32Status === 'idle' || esp32Status === 'waiting'
        ? 'var(--yellow)'
        : 'var(--red)'

  const statusLabel =
    esp32Status === 'connected' || esp32Status === 'active'
      ? 'Connected'
      : esp32Status === 'idle' || esp32Status === 'waiting'
        ? 'Idle'
        : 'Disconnected'

  const secondsAgo = lastSeenMs != null ? Math.round((Date.now() - lastSeenMs) / 1000) : null

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      gap: '24px',
      padding: '12px 16px',
      background: 'var(--bg-card)',
      border: '1px solid var(--border)',
      borderRadius: '8px',
      flexWrap: 'wrap'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <div style={{
          width: '10px',
          height: '10px',
          borderRadius: '50%',
          backgroundColor: statusColor
        }} />
        <span>{statusLabel}</span>
      </div>

      {activeSessionId && (
        <div style={{ color: 'var(--text-secondary)' }}>
          Session: <code style={{ color: 'var(--blue)' }}>{activeSessionId}</code>
        </div>
      )}

      {secondsAgo != null && (
        <div style={{ color: 'var(--text-secondary)' }}>
          Last seen: {secondsAgo}s ago
        </div>
      )}

      <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '6px' }}>
        <div style={{
          width: '8px',
          height: '8px',
          borderRadius: '50%',
          backgroundColor: isConnected ? 'var(--green)' : 'var(--red)'
        }} />
        <span style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
          {isConnected ? 'WS' : 'WS off'}
        </span>
      </div>
    </div>
  )
}
