import { useSensor } from '../context/SensorContext'

export default function LogsPanel({ onViewAll }) {
  const { logs } = useSensor()

  const formatTimestamp = (ts) => {
    if (!ts) return '—'
    const d = new Date(ts)
    return d.toLocaleTimeString()
  }

  const getLevelClass = (level) => {
    return level || 'INFO'
  }

  return (
    <div className="glass-card" style={{ overflow: 'hidden' }}>
      <div style={{
        padding: '14px 18px',
        borderBottom: '1px solid var(--glass-border)',
        fontSize: '14px',
        fontWeight: 600,
        color: 'var(--slate-300)',
        fontFamily: "'DM Sans', sans-serif"
      }}>
        System Logs
      </div>
      <div style={{
        maxHeight: '450px',
        overflowY: 'auto',
        fontFamily: "'JetBrains Mono', monospace",
        fontSize: '12px'
      }}>
        <table className="glass-table">
          <thead>
            <tr>
              <th>Time</th>
              <th>Level</th>
              <th>Source</th>
              <th>Message</th>
            </tr>
          </thead>
          <tbody>
            {logs.length === 0 ? (
              <tr>
                <td colSpan={4} style={{ padding: '24px', textAlign: 'center', color: 'var(--slate-500)' }}>
                  No logs yet
                </td>
              </tr>
            ) : (
              logs.map((log, i) => (
                <tr
                  key={log.id || i}
                  style={{
                    animation: log.level === 'ERROR' && i < 3 ? 'flash-error 1s ease-out' : 'none'
                  }}
                >
                  <td style={{ color: 'var(--slate-500)', whiteSpace: 'nowrap' }}>
                    {formatTimestamp(log.timestamp || log.time || log.created_at)}
                  </td>
                  <td>
                    <span className={`level-badge ${getLevelClass(log.level)}`}>
                      {log.level || 'INFO'}
                    </span>
                  </td>
                  <td style={{ color: 'var(--slate-500)' }}>
                    {log.source || '—'}
                  </td>
                  <td style={{ color: 'var(--slate-300)' }}>
                    {log.message || '—'}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      <div style={{
        padding: '10px 14px',
        borderTop: '1px solid var(--glass-border)',
        textAlign: 'right'
      }}>
        <button
          onClick={onViewAll}
          style={{
            background: 'none',
            border: 'none',
            color: 'var(--cyan)',
            fontSize: '13px',
            cursor: 'pointer',
            fontFamily: "'DM Sans', sans-serif",
            fontWeight: 500,
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
            marginLeft: 'auto',
            padding: '6px 12px',
            borderRadius: '6px',
            transition: 'all 0.2s ease'
          }}
          onMouseEnter={(e) => e.target.style.background = 'rgba(34, 211, 238, 0.1)'}
          onMouseLeave={(e) => e.target.style.background = 'transparent'}
        >
          View all logs <span style={{ fontSize: '10px' }}>→</span>
        </button>
      </div>
    </div>
  )
}