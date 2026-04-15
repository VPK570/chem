import { createContext, useContext, useState, useEffect, useCallback, useMemo } from 'react'
import { useWebSocket } from '../hooks/useWebSocket'
import { fetchStatus, fetchSessions, fetchSessionReadings, fetchLogs } from '../api'

const SensorContext = createContext(null)

export function useSensor() {
  const ctx = useContext(SensorContext)
  if (!ctx) throw new Error('useSensor must be used within SensorProvider')
  return ctx
}

export function SensorProvider({ children }) {
  const [latestReading, setLatestReading] = useState(null)
  const [chartData, setChartData] = useState({
    conductivity: [],
    temperature: [],
    humidity: []
  })
  const [esp32Status, setEsp32Status] = useState('disconnected')
  const [lastSeenMs, setLastSeenMs] = useState(null)
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [activeSessions, setActiveSessions] = useState([])
  const [logs, setLogs] = useState([])
  const [selectedSession, setSelectedSession] = useState(null)
  const [historicalReadings, setHistoricalReadings] = useState([])
  const [analysisResult, setAnalysisResult] = useState(null)  // NEW: analysis result

  const { isConnected, lastMessage } = useWebSocket()

  const addToChart = useCallback((data) => {
    setChartData(prev => {
      const next = {
        conductivity: [...prev.conductivity, { time: data.timestamp || Date.now(), value: data.conductivity }],
        temperature: [...prev.temperature, { time: data.timestamp || Date.now(), value: data.temperature }],
        humidity: [...prev.humidity, { time: data.timestamp || Date.now(), value: data.humidity }]
      }
      if (next.conductivity.length > 60) next.conductivity.shift()
      if (next.temperature.length > 60) next.temperature.shift()
      if (next.humidity.length > 60) next.humidity.shift()
      return next
    })
  }, [])

  useEffect(() => {
    const poll = async () => {
      try {
        const status = await fetchStatus()
        setEsp32Status(status.esp32_status || status.status || 'disconnected')
        setLastSeenMs(status.last_seen_ms ?? null)
        setActiveSessionId(status.active_session_id ?? null)
      } catch {
        setEsp32Status('disconnected')
      }
    }
    poll()
    const interval = setInterval(poll, 3000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    const poll = async () => {
      try {
        const sessions = await fetchSessions()
        setActiveSessions(sessions.sessions || sessions || [])
      } catch {
        setActiveSessions([])
      }
    }
    poll()
    const interval = setInterval(poll, 10000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    const poll = async () => {
      try {
        const result = await fetchLogs(100)
        setLogs(result.logs || result || [])
      } catch {
        setLogs([])
      }
    }
    poll()
    const interval = setInterval(poll, 5000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    if (!lastMessage) return

    if (lastMessage.type === 'reading') {
      setLatestReading(lastMessage.data || lastMessage)
      addToChart(lastMessage.data || lastMessage)
    } else if (lastMessage.type === 'status') {
      setEsp32Status(lastMessage.esp32_status || lastMessage.status || 'unknown')
    } else if (lastMessage.type === 'analysis_result') {
      // Handle analysis results from test mode (includes errors like insufficient_data)
      const classification = lastMessage.classification
      const normalizedClass = classification?.toLowerCase() || 'unknown'
      
      setAnalysisResult({
        session_id: lastMessage.session_id,
        classification: normalizedClass,
        details: lastMessage.details,
        message: lastMessage.message || null,
        timestamp: Date.now()
      })
    } else if (lastMessage.type === 'history') {
      const readings = lastMessage.readings || lastMessage.data || []
      setHistoricalReadings(readings)
      setChartData({
        conductivity: readings.slice(-60).map(r => ({ time: r.timestamp || Date.now(), value: r.conductivity })),
        temperature: readings.slice(-60).map(r => ({ time: r.timestamp || Date.now(), value: r.temperature })),
        humidity: readings.slice(-60).map(r => ({ time: r.timestamp || Date.now(), value: r.humidity }))
      })
    }
  }, [lastMessage, addToChart])

  useEffect(() => {
    if (selectedSession) {
      const load = async () => {
        try {
          const readings = await fetchSessionReadings(selectedSession)
          const data = readings.readings || readings || []
          setHistoricalReadings(data)
          setChartData({
            conductivity: data.slice(-60).map(r => ({ time: r.timestamp || Date.now(), value: r.conductivity })),
            temperature: data.slice(-60).map(r => ({ time: r.timestamp || Date.now(), value: r.temperature })),
            humidity: data.slice(-60).map(r => ({ time: r.timestamp || Date.now(), value: r.humidity }))
          })
        } catch {
          setHistoricalReadings([])
          setChartData({ conductivity: [], temperature: [], humidity: [] })
        }
      }
      load()
    } else {
      setHistoricalReadings([])
    }
  }, [selectedSession])

  const value = useMemo(() => ({
    latestReading,
    chartData,
    esp32Status,
    lastSeenMs,
    activeSessionId,
    activeSessions,
    logs,
    selectedSession,
    setSelectedSession,
    historicalReadings,
    addToChart,
    isConnected,
    analysisResult,
    setAnalysisResult
  }), [
    latestReading,
    chartData,
    esp32Status,
    lastSeenMs,
    activeSessionId,
    activeSessions,
    logs,
    selectedSession,
    historicalReadings,
    addToChart,
    isConnected,
    analysisResult
  ])

  return (
    <SensorContext.Provider value={value}>
      {children}
    </SensorContext.Provider>
  )
}
