import { useSensor } from '../context/SensorContext'

export default function SensorCards() {
  const { latestReading } = useSensor()

  const cards = [
    {
      label: 'Conductivity',
      value: latestReading?.conductivity,
      unit: 'mS/cm',
      color: 'var(--blue)'
    },
    {
      label: 'Temperature',
      value: latestReading?.temperature,
      unit: '°C',
      color: 'var(--yellow)'
    },
    {
      label: 'Humidity',
      value: latestReading?.humidity,
      unit: '%',
      color: 'var(--green)'
    }
  ]

  return (
    <div style={{
      display: 'grid',
      gridTemplateColumns: 'repeat(3, 1fr)',
      gap: '16px'
    }}>
      {cards.map(card => (
        <div key={card.label} style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: '8px',
          padding: '20px',
          textAlign: 'center'
        }}>
          <div style={{ fontSize: '14px', color: 'var(--text-secondary)', marginBottom: '8px' }}>
            {card.label}
          </div>
          <div style={{ fontSize: '36px', fontWeight: 700, color: card.color, fontFamily: 'monospace' }}>
            {card.value !== undefined && card.value !== null ? card.value.toFixed(2) : '—'}
          </div>
          <div style={{ fontSize: '14px', color: 'var(--text-secondary)', marginTop: '4px' }}>
            {card.unit}
          </div>
        </div>
      ))}
    </div>
  )
}
