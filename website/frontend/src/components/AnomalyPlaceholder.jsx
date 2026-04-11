export default function AnomalyPlaceholder({ onNavigate }) {
  return (
    <div 
      className="glass-card" 
      style={{ padding: '24px' }}
      onClick={() => onNavigate && onNavigate('ml')}
    >
      <h3 style={{ 
        fontSize: '16px', 
        fontWeight: 600, 
        marginBottom: '10px',
        color: 'var(--slate-300)',
        fontFamily: "'DM Sans', sans-serif"
      }}>
        ◆ Anomaly Detection
      </h3>
      <p style={{ 
        fontSize: '14px', 
        color: 'var(--slate-400)', 
        marginBottom: '18px', 
        lineHeight: 1.6
      }}>
        ML-powered quality screening for pharmaceutical syrup.
        Configure parameters and analyze samples.
      </p>
      <button
        onClick={(e) => { e.stopPropagation(); onNavigate && onNavigate('ml') }}
        className="glass-button"
        style={{
          padding: '10px 20px',
          fontSize: '14px',
          display: 'flex',
          alignItems: 'center',
          gap: '8px'
        }}
      >
        Open Panel →
      </button>
    </div>
  )
}