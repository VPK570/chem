import { useSensor } from '../context/SensorContext'

export default function SensorCards() {
  const { latestReading } = useSensor()

  const cards = [
    {
      label: 'Conductivity',
      value: latestReading?.conductivity,
      unit: 'mS/cm',
      color: 'var(--cyan)'
    },
    {
      label: 'Temperature',
      value: latestReading?.temperature,
      unit: '°C',
      color: 'var(--amber)'
    },
    {
      label: 'Humidity',
      value: latestReading?.humidity,
      unit: '%',
      color: 'var(--emerald)'
    }
  ]

  return (
    <div style={{
      display: 'grid',
      gridTemplateColumns: 'repeat(3, 1fr)',
      gap: '16px'
    }}>
      {cards.map(card => (
        <div 
          key={card.label} 
          className="glass-card"
          style={{
            padding: '24px',
            textAlign: 'center',
            cursor: 'default'
          }}
        >
          <div className="label" style={{ marginBottom: '12px' }}>
            {card.label}
          </div>
          <div 
            className="mono-data" 
            style={{ 
              fontSize: '40px', 
              color: card.color,
              textShadow: `0 0 30px ${card.color}40`
            }}
          >
            {card.value !== undefined && card.value !== null ? card.value.toFixed(2) : '—'}
          </div>
          <div style={{ 
            fontSize: '14px', 
            color: 'var(--slate-500)', 
            marginTop: '8px',
            fontFamily: "'DM Sans', sans-serif"
          }}>
            {card.unit}
          </div>
        </div>
      ))}
    </div>
  )
}