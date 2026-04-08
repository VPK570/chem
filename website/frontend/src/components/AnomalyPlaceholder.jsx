export default function AnomalyPlaceholder() {
  return (
    <div style={{
      background: 'var(--bg-card)',
      border: '1px solid var(--border)',
      borderRadius: '8px',
      padding: '24px',
      opacity: 0.6
    }}>
      <h3 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '8px', color: 'var(--text-secondary)' }}>
        Anomaly Detection — Coming Soon
      </h3>
      <p style={{ fontSize: '14px', color: 'var(--text-secondary)', marginBottom: '16px', lineHeight: 1.6 }}>
        Machine learning-powered anomaly detection will automatically identify unusual patterns in soil sensor data, alerting you to potential issues before they become critical.
      </p>
      <button
        disabled
        style={{
          padding: '10px 20px',
          background: 'var(--border)',
          color: 'var(--text-secondary)',
          border: 'none',
          borderRadius: '6px',
          fontSize: '14px',
          cursor: 'not-allowed',
          opacity: 0.5
        }}
      >
        Enable ML Detection
      </button>
    </div>
  )
}
