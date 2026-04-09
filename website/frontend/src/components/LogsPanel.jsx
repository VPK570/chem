import { useSensor } from '../context/SensorContext'

const levelColors = {
  INFO: 'var(--text-secondary)',
  WARNING: 'var(--yellow)',
  ERROR: 'var(--red)',
  DEBUG: 'var(--blue)'
}

export default function LogsPanel({ onViewAll }) {
  const { logs } = useSensor()

  const formatTimestamp = (ts) => {
    if (!ts) return '—'
    const d = new Date(ts)
    return d.toLocaleTimeString()
  }

  return (
    <div style={{
      background: 'var(--bg-card)',
      border: '1px solid var(--border)',
      borderRadius: '8px',
      overflow: 'hidden'
    }}>
      <div style={{
        padding: '12px 16px',
        borderBottom: '1px solid var(--border)',
        fontSize: '14px',
        fontWeight: 600
      }}>
        System Logs
      </div>
<div style={{
          maxHeight: '450px',
          overflowY: 'auto',
          fontFamily: 'monospace',
          fontSize: '12px'
        }}>
        <table style={{
          width: '100%',
          borderCollapse: 'collapse'
        }}>
          <thead>
            <tr style={{ borderBottom: '1px solid var(--border)' }}>
              <th style={{ padding: '8px 12px', textAlign: 'left', color: 'var(--text-secondary)', fontWeight: 500 }}>Time</th>
              <th style={{ padding: '8px 12px', textAlign: 'left', color: 'var(--text-secondary)', fontWeight: 500 }}>Level</th>
              <th style={{ padding: '8px 12px', textAlign: 'left', color: 'var(--text-secondary)', fontWeight: 500 }}>Source</th>
              <th style={{ padding: '8px 12px', textAlign: 'left', color: 'var(--text-secondary)', fontWeight: 500 }}>Message</th>
            </tr>
          </thead>
          <tbody>
            {logs.length === 0 ? (
              <tr>
                <td colSpan={4} style={{ padding: '16px', textAlign: 'center', color: 'var(--text-secondary)' }}>
                  No logs
                </td>
              </tr>
            ) : (
              logs.map((log, i) => (
                <tr
                  key={log.id || i}
                  style={{
                    borderBottom: '1px solid var(--border)',
                    animation: log.level === 'ERROR' && i < 3 ? 'flash-error 1s ease-out' : 'none'
                  }}
                >
                  <td style={{ padding: '6px 12px', color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>
                    {formatTimestamp(log.timestamp || log.time || log.created_at)}
                  </td>
                  <td style={{ padding: '6px 12px' }}>
                    <span style={{
                      display: 'inline-block',
                      padding: '2px 8px',
                      borderRadius: '4px',
                      fontSize: '11px',
                      fontWeight: 600,
                      backgroundColor: levelColors[log.level] || 'var(--text-secondary)',
                      color: 'var(--bg-primary)'
                    }}>
                      {log.level || 'INFO'}
                    </span>
                  </td>
                  <td style={{ padding: '6px 12px', color: 'var(--text-secondary)' }}>
                    {log.source || '—'}
                  </td>
                  <td style={{ padding: '6px 12px', color: 'var(--text-primary)' }}>
                    {log.message || '—'}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      <div style={{
        padding: '8px 12px',
        borderTop: '1px solid var(--border)',
        textAlign: 'right'
      }}>
        <button
          onClick={onViewAll}
          style={{
            background: 'none',
            border: 'none',
            color: 'var(--blue)',
            fontSize: '13px',
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '4px',
            marginLeft: 'auto'
          }}
        >
          View all logs →
        </button>
      </div>
    </div>
  )
}
