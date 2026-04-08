import { SensorProvider } from './context/SensorContext'
import StatusBar from './components/StatusBar'
import SensorCards from './components/SensorCards'
import SensorCharts from './components/SensorCharts'
import LogsPanel from './components/LogsPanel'
import SessionSelector from './components/SessionSelector'
import AnomalyPlaceholder from './components/AnomalyPlaceholder'

export default function App() {
  return (
    <SensorProvider>
      <div style={{
        maxWidth: '1400px',
        margin: '0 auto',
        padding: '16px',
        display: 'flex',
        flexDirection: 'column',
        gap: '16px'
      }}>
        <StatusBar />
        <div style={{
          display: 'grid',
          gridTemplateColumns: '2fr 1fr',
          gap: '16px'
        }}>
          <div style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '16px'
          }}>
            <SessionSelector />
            <SensorCards />
            <SensorCharts />
            <AnomalyPlaceholder />
          </div>
          <div>
            <LogsPanel />
          </div>
        </div>
      </div>
    </SensorProvider>
  )
}
