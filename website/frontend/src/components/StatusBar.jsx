import { useSensor } from '../context/SensorContext'

export default function StatusBar() {
  const { esp32Status, activeSessionId, lastSeenMs, isConnected } = useSensor()

  const getStatusClass = () => {
    if (esp32Status === 'connected' || esp32Status === 'active' || esp32Status === 'ready') return 'ready'
    if (esp32Status === 'idle' || esp32Status === 'waiting') return 'idle'
    return 'disconnected'
  }

  const getStatusLabel = () => {
    if (esp32Status === 'connected' || esp32Status === 'active') return 'Connected'
    if (esp32Status === 'ready') return 'Ready'
    if (esp32Status === 'idle' || esp32Status === 'waiting') return 'Idle'
    return 'Disconnected'
  }

  const secondsAgo = lastSeenMs != null ? Math.round((Date.now() - lastSeenMs) / 1000) : null

  return (
    <div className="glass-card" style={{
      display: 'flex',
      alignItems: 'center',
      gap: '32px',
      padding: '14px 20px',
      flexWrap: 'wrap'
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
        <span className={`status-dot ${getStatusClass()}`} />
        <span style={{ 
          fontWeight: 600, 
          color: 'var(--cyan)',
          fontFamily: "'DM Sans', sans-serif",
          fontSize: '14px'
        }}>
          {getStatusLabel()}
        </span>
      </div>

      {activeSessionId && (
        <div style={{ color: 'var(--slate-400)', fontSize: '14px' }}>
          <span style={{ color: 'var(--slate-500)' }}>Session</span>
          <span style={{ color: 'var(--cyan)', marginLeft: '8px', fontFamily: "'JetBrains Mono', monospace" }}>
            {activeSessionId}
          </span>
        </div>
      )}

      {secondsAgo != null && (
        <div style={{ color: 'var(--slate-400)', fontSize: '14px' }}>
          <span style={{ color: 'var(--slate-500)' }}>Last update</span>
          <span style={{ color: 'var(--slate-300)', marginLeft: '8px', fontFamily: "'JetBrains Mono', monospace" }}>
            {secondsAgo}s ago
          </span>
        </div>
      )}

      <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '8px' }}>
        <span className={`status-dot ${isConnected ? 'ready' : 'disconnected'}`} />
        <span style={{ 
          fontSize: '12px', 
          color: 'var(--slate-500)',
          fontFamily: "'JetBrains Mono', monospace",
          letterSpacing: '0.5px'
        }}>
          {isConnected ? 'WS CONNECTED' : 'WS OFFLINE'}
        </span>
      </div>
    </div>
  )
}