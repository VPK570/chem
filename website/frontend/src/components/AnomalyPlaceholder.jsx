export default function AnomalyPlaceholder({ onNavigate }) {
  return (
    <div style={{
      background: 'var(--bg-card)',
      border: '1px solid var(--border)',
      borderRadius: '8px',
      padding: '24px'
    }}>
      <h3 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '8px' }}>
        Anomaly Detection
      </h3>
      <p style={{ fontSize: '14px', color: 'var(--text-secondary)', marginBottom: '16px', lineHeight: 1.6 }}>
        Machine learning-powered anomaly detection for pharmaceutical syrup quality screening.
        Configure training parameters and analyze samples.
      </p>
      <button
        onClick={() => onNavigate && onNavigate('ml')}
        style={{
          padding: '10px 20px',
          background: 'var(--blue)',
          color: 'white',
          border: 'none',
          borderRadius: '6px',
          fontSize: '14px',
          cursor: 'pointer'
        }}
      >
        Open ML Panel →
      </button>
    </div>
  )
}
