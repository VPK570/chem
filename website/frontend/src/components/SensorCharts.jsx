import { useMemo } from 'react'
import { Chart as ChartJS, CategoryScale, LinearScale, LineElement, PointElement, LineController, Title, Tooltip, Legend } from 'chart.js'
import { Line } from 'react-chartjs-2'
import { useSensor } from '../context/SensorContext'

ChartJS.register(CategoryScale, LinearScale, LineElement, PointElement, LineController, Title, Tooltip, Legend)

const chartOptions = (title, color) => ({
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
    title: {
      display: true,
      text: title,
      color: '#94a3b8',
      font: { size: 13, family: "'DM Sans', sans-serif", weight: '500' }
    },
    tooltip: {
      mode: 'index',
      intersect: false,
      backgroundColor: 'rgba(10, 14, 23, 0.95)',
      borderColor: 'rgba(255, 255, 255, 0.1)',
      borderWidth: 1,
      padding: 12,
      cornerRadius: 8,
      titleFont: { family: "'DM Sans', sans-serif" },
      bodyFont: { family: "'JetBrains Mono', monospace" },
      titleColor: '#e2e8f0',
      bodyColor: color,
      displayColors: false
    }
  },
  scales: {
    x: {
      display: true,
      grid: { color: 'rgba(255, 255, 255, 0.03)' },
      ticks: {
        color: '#64748b',
        maxTicksLimit: 8,
        font: { size: 11, family: "'DM Sans', sans-serif" }
      }
    },
    y: {
      beginAtZero: false,
      grid: { color: 'rgba(255, 255, 255, 0.03)' },
      ticks: {
        color: '#64748b',
        font: { size: 11, family: "'JetBrains Mono', monospace" }
      }
    }
  },
  elements: {
    line: {
      tension: 0.3,
      borderWidth: 2,
      fill: false
    },
    point: {
      radius: 0,
      hitRadius: 5,
      hoverRadius: 4
    }
  },
  animation: { duration: 300 }
})

function buildChartData(points, color, label) {
  return {
    labels: points.map((_, i) => i),
    datasets: [{
      label,
      data: points.map(p => p.value),
      borderColor: color,
      backgroundColor: color,
      borderWidth: 2,
      tension: 0.3,
      pointRadius: 0,
      fill: false
    }]
  }
}

export default function SensorCharts() {
  const { chartData, selectedSession } = useSensor()

  const conductivityData = useMemo(
    () => buildChartData(chartData.conductivity, '#22d3ee', 'Conductivity'),
    [chartData.conductivity]
  )

  const temperatureData = useMemo(
    () => buildChartData(chartData.temperature, '#fbbf24', 'Temperature'),
    [chartData.temperature]
  )

  const humidityData = useMemo(
    () => buildChartData(chartData.humidity, '#34d399', 'Humidity'),
    [chartData.humidity]
  )

  const modeLabel = selectedSession ? `Historical: ${selectedSession}` : '○ Live Data'

  return (
    <div className="glass-card" style={{ padding: '20px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div style={{ 
        fontSize: '13px', 
        color: 'var(--slate-400)',
        fontFamily: "'DM Sans', sans-serif",
        display: 'flex',
        alignItems: 'center',
        gap: '8px'
      }}>
        <span style={{ 
          width: '6px', 
          height: '6px', 
          borderRadius: '50%', 
          background: selectedSession ? 'var(--amber)' : 'var(--emerald)',
          boxShadow: selectedSession ? '0 0 8px var(--amber-glow)' : '0 0 8px var(--emerald-glow)'
        }} />
        {modeLabel}
      </div>
      <div style={{ height: '150px' }}>
        <Line data={conductivityData} options={chartOptions('Conductivity (mS/cm)', '#22d3ee')} />
      </div>
      <div style={{ height: '150px' }}>
        <Line data={temperatureData} options={chartOptions('Temperature (°C)', '#fbbf24')} />
      </div>
      <div style={{ height: '150px' }}>
        <Line data={humidityData} options={chartOptions('Humidity (%)', '#34d399')} />
      </div>
    </div>
  )
}