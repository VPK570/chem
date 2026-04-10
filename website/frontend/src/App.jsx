import { useState } from 'react'
import { SensorProvider } from './context/SensorContext'
import StatusBar from './components/StatusBar'
import SensorCards from './components/SensorCards'
import SensorCharts from './components/SensorCharts'
import LogsPanel from './components/LogsPanel'
import SessionSelector from './components/SessionSelector'
import AnomalyPlaceholder from './components/AnomalyPlaceholder'
import NavBar from './components/NavBar'
import LogsPage from './components/LogsPage'
import DbExplorer from './components/DbExplorer'
import MLPage from './components/MLPage'

export default function App() {
  const [currentPage, setCurrentPage] = useState('dashboard')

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
        <NavBar currentPage={currentPage} setCurrentPage={setCurrentPage} />
        
        {currentPage === 'dashboard' && (
          <>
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
                <AnomalyPlaceholder onNavigate={setCurrentPage} />
              </div>
              <div>
                <LogsPanel onViewAll={() => setCurrentPage('logs')} />
              </div>
            </div>
          </>
        )}

        {currentPage === 'logs' && <LogsPage />}
        
        {currentPage === 'db' && <DbExplorer />}

        {currentPage === 'ml' && <MLPage />}
      </div>
    </SensorProvider>
  )
}