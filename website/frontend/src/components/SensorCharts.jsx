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
      color: '#8b949e',
      font: { size: 13 }
    },
    tooltip: {
      mode: 'index',
      intersect: false
    }
  },
  scales: {
    x: {
      display: true,
      grid: { color: 'rgba(48, 54, 61, 0.5)' },
      ticks: {
        color: '#8b949e',
        maxTicksLimit: 8,
        font: { size: 11 }
      }
    },
    y: {
      beginAtZero: false,
      grid: { color: 'rgba(48, 54, 61, 0.5)' },
      ticks: {
        color: '#8b949e',
        font: { size: 11 }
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
    () => buildChartData(chartData.conductivity, '#58a6ff', 'Conductivity'),
    [chartData.conductivity]
  )

  const temperatureData = useMemo(
    () => buildChartData(chartData.temperature, '#d29922', 'Temperature'),
    [chartData.temperature]
  )

  const humidityData = useMemo(
    () => buildChartData(chartData.humidity, '#3fb950', 'Humidity'),
    [chartData.humidity]
  )

  const modeLabel = selectedSession ? `Historical: ${selectedSession}` : 'Live Data'

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>{modeLabel}</div>
      <div style={{ height: '150px' }}>
        <Line data={conductivityData} options={chartOptions('Conductivity (mS/cm)', '#58a6ff')} />
      </div>
      <div style={{ height: '150px' }}>
        <Line data={temperatureData} options={chartOptions('Temperature (°C)', '#d29922')} />
      </div>
      <div style={{ height: '150px' }}>
        <Line data={humidityData} options={chartOptions('Humidity (%)', '#3fb950')} />
      </div>
    </div>
  )
}
