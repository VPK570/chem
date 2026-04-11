import { useState, useEffect, useRef } from 'react'
import { fetchStatus, fetchControlStatus, startCollection, stopCollection, fetchCollectionStatus } from '../api'
import { useSensor } from '../context/SensorContext'

export default function ControlPanel() {
  const { analysisResult, setAnalysisResult } = useSensor()
  const [mode, setMode] = useState('training')
  const [duration, setDuration] = useState(60)
  const [dilution, setDilution] = useState(0)
  const [isCollecting, setIsCollecting] = useState(false)
  const [progress, setProgress] = useState(0)
  const [status, setStatus] = useState({ esp32_status: 'disconnected' })
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  
  const pollInterval = useRef(null)
  const progressInterval = useRef(null)

  useEffect(() => {
    loadStatus()
    loadCollectionStatus()
    
    const interval = setInterval(() => {
      loadStatus()
      loadCollectionStatus()
    }, 2000)
    
    return () => {
      clearInterval(interval)
      if (pollInterval.current) clearInterval(pollInterval.current)
      if (progressInterval.current) clearInterval(progressInterval.current)
    }
  }, [])

  // Handle analysis results from test mode
  useEffect(() => {
    if (analysisResult) {
      setResult(analysisResult)
      setIsCollecting(false)
      if (progressInterval.current) {
        clearInterval(progressInterval.current)
      }
    }
  }, [analysisResult])

  async function loadStatus() {
    try {
      const s = await fetchStatus()
      setStatus(s)
    } catch (err) {
      console.error('Status error:', err)
    }
  }

  async function loadCollectionStatus() {
    try {
      const cs = await fetchCollectionStatus()
      setIsCollecting(cs.is_collecting)
      setProgress(cs.progress || 0)
    } catch (err) {
      console.error('Collection status error:', err)
    }
  }

  async function handleStart() {
    setLoading(true)
    setError(null)
    setResult(null)
    
    try {
      const response = await startCollection({
        mode,
        duration,
        dilution_pct: dilution,
        concentration_pct: 100 - dilution,
        label: `${100 - dilution}% concentration, ${dilution}% dilution`
      })
      
      if (response.status === 'started') {
        setIsCollecting(true)
        setProgress(0)
        
        progressInterval.current = setInterval(() => {
          setProgress(prev => {
            if (prev >= duration) {
              clearInterval(progressInterval.current)
              return duration
            }
            return prev + 1
          })
        }, 1000)
      }
    } catch (err) {
      setError(err.message || 'Failed to start collection')
    } finally {
      setLoading(false)
    }
  }

  async function handleStop() {
    setLoading(true)
    try {
      await stopCollection()
      setIsCollecting(false)
      if (progressInterval.current) {
        clearInterval(progressInterval.current)
      }
    } catch (err) {
      setError(err.message || 'Failed to stop')
    } finally {
      setLoading(false)
    }
  }

  const isConnected = status.esp32_status === 'connected' || status.esp32_status === 'ready'
  const isDisabled = !isConnected || loading

  return (
    <div className="glass-card" style={{ padding: '22px' }}>
      <h3 style={{ 
        fontSize: '16px', 
        fontWeight: 600, 
        marginBottom: '18px',
        color: 'var(--slate-300)',
        fontFamily: "'DM Sans', sans-serif"
      }}>
        ◆ Sensor Collection
      </h3>
      
      {/* Connection Status */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        marginBottom: '18px',
        padding: '10px 14px',
        background: isConnected ? 'rgba(52, 211, 153, 0.08)' : 'rgba(248, 113, 113, 0.08)',
        borderRadius: '10px',
        border: `1px solid ${isConnected ? 'rgba(52, 211, 153, 0.3)' : 'rgba(248, 113, 113, 0.3)'}`
      }}>
        <span className={`status-dot ${isConnected ? 'ready' : 'disconnected'}`} />
        <span style={{ 
          fontSize: '14px', 
          color: isConnected ? 'var(--emerald)' : 'var(--coral)',
          fontWeight: 500
        }}>
          ESP32: {isConnected ? 'READY' : status.esp32_status?.toUpperCase() || 'OFFLINE'}
        </span>
      </div>

      {/* Mode Selector */}
      <div style={{ marginBottom: '18px' }}>
        <label className="label" style={{ marginBottom: '10px', display: 'block' }}>
          Mode
        </label>
        <div style={{ display: 'flex', gap: '10px' }}>
          <button
            onClick={() => setMode('training')}
            disabled={isCollecting || isDisabled}
            style={{
              flex: 1,
              padding: '12px 16px',
              background: mode === 'training' ? 'rgba(34, 211, 238, 0.15)' : 'transparent',
              color: mode === 'training' ? 'var(--cyan)' : 'var(--slate-400)',
              border: `1px solid ${mode === 'training' ? 'var(--cyan)' : 'var(--glass-border)'}`,
              borderRadius: '10px',
              cursor: isCollecting || isDisabled ? 'not-allowed' : 'pointer',
              opacity: isCollecting || isDisabled ? 0.5 : 1,
              fontFamily: "'DM Sans', sans-serif",
              fontWeight: 500,
              transition: 'all 0.2s ease'
            }}
          >
            ◆ Training
          </button>
          <button
            onClick={() => setMode('test')}
            disabled={isCollecting || isDisabled}
            style={{
              flex: 1,
              padding: '12px 16px',
              background: mode === 'test' ? 'rgba(251, 191, 36, 0.15)' : 'transparent',
              color: mode === 'test' ? 'var(--amber)' : 'var(--slate-400)',
              border: `1px solid ${mode === 'test' ? 'var(--amber)' : 'var(--glass-border)'}`,
              borderRadius: '10px',
              cursor: isCollecting || isDisabled ? 'not-allowed' : 'pointer',
              opacity: isCollecting || isDisabled ? 0.5 : 1,
              fontFamily: "'DM Sans', sans-serif",
              fontWeight: 500,
              transition: 'all 0.2s ease'
            }}
          >
            ◆ Analyze
          </button>
        </div>
      </div>

      {/* Duration Slider */}
      <div style={{ marginBottom: '18px' }}>
        <label style={{ 
          fontSize: '13px', 
          color: 'var(--slate-400)', 
          display: 'block', 
          marginBottom: '10px',
          fontFamily: "'DM Sans', sans-serif"
        }}>
          Duration: <span className="mono-data" style={{ color: 'var(--cyan)' }}>{duration}</span>s
        </label>
        <input
          type="range"
          min="30"
          max="120"
          step="10"
          value={duration}
          onChange={(e) => setDuration(parseInt(e.target.value))}
          disabled={isCollecting || isDisabled}
          style={{
            width: '100%',
            cursor: isCollecting || isDisabled ? 'not-allowed' : 'pointer',
            opacity: isCollecting || isDisabled ? 0.5 : 1,
            accentColor: 'var(--cyan)'
          }}
        />
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: 'var(--slate-500)', marginTop: '4px' }}>
          <span>30s</span>
          <span>60s</span>
          <span>90s</span>
          <span>120s</span>
        </div>
      </div>

      {/* Dilution Input */}
      {mode === 'training' && (
        <div style={{ marginBottom: '18px' }}>
          <label className="label" style={{ marginBottom: '10px', display: 'block' }}>
            Dilution Level (for labeling)
          </label>
          <select
            value={dilution}
            onChange={(e) => setDilution(parseFloat(e.target.value))}
            disabled={isCollecting || isDisabled}
            className="glass-input"
            style={{
              width: '100%',
              cursor: isCollecting || isDisabled ? 'not-allowed' : 'pointer'
            }}
          >
            <option value={0}>0% (Pure syrup - 100% concentration)</option>
            <option value={5}>5% (95% concentration)</option>
            <option value={10}>10% (90% concentration)</option>
            <option value={15}>15% (85% concentration)</option>
            <option value={20}>20% (80% concentration)</option>
            <option value={25}>25% (75% concentration)</option>
            <option value={30}>30% (70% concentration)</option>
          </select>
        </div>
      )}

      {/* Progress Bar */}
      {isCollecting && (
        <div style={{ marginBottom: '18px' }}>
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            fontSize: '13px',
            marginBottom: '6px',
            color: 'var(--slate-400)'
          }}>
            <span>◆ Collecting...</span>
            <span className="mono-data" style={{ color: 'var(--cyan)' }}>
              {progress}s / {duration}s
            </span>
          </div>
          <div style={{
            height: '8px',
            background: 'rgba(10, 14, 23, 0.6)',
            borderRadius: '4px',
            overflow: 'hidden'
          }}>
            <div style={{
              height: '100%',
              width: `${(progress / duration) * 100}%`,
              background: 'linear-gradient(90deg, var(--cyan), var(--blue))',
              transition: 'width 1s linear',
              boxShadow: '0 0 12px var(--cyan-glow)'
            }} />
          </div>
          <p style={{ fontSize: '12px', color: 'var(--slate-500)', marginTop: '8px', margin: 0 }}>
            First 10 seconds discarded as transient
          </p>
        </div>
      )}

      {/* Start/Stop Button */}
      <button
        onClick={isCollecting ? handleStop : handleStart}
        disabled={isDisabled}
        className="glass-button"
        style={{
          width: '100%',
          padding: '14px',
          fontSize: '15px',
          fontWeight: 600,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '10px',
          background: isCollecting ? 'var(--coral)' : (isDisabled ? 'var(--slate-500)' : 'var(--cyan)')
        }}
      >
        {loading ? (
          '◌ Processing...'
        ) : isCollecting ? (
          '◼ Stop Collection'
        ) : mode === 'training' ? (
          '▶ Start Training'
        ) : (
          '▶ Analyze Sample'
        )}
      </button>

        {/* Error Display */}
        {error && (
          <div style={{
            marginTop: '14px',
            padding: '12px 14px',
            background: 'rgba(248, 113, 113, 0.1)',
            borderRadius: '8px',
            color: 'var(--coral)',
            fontSize: '13px',
            fontFamily: "'JetBrains Mono', monospace"
          }}>
            {error}
          </div>
        )}

        {/* Analysis Result Display */}
        {result && (
          <div style={{
            marginTop: '14px',
            padding: '16px',
            background: 'rgba(52, 211, 153, 0.1)',
            borderRadius: '10px',
            border: '1px solid rgba(52, 211, 153, 0.3)'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
              <span style={{ fontSize: '14px', fontWeight: 600, color: 'var(--emerald)' }}>
                ◆ Analysis Result
              </span>
              <button
                onClick={() => { setResult(null); setAnalysisResult(null) }}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--slate-500)',
                  cursor: 'pointer',
                  fontSize: '16px'
                }}
              >
                ×
              </button>
            </div>
            <div style={{ fontSize: '20px', fontWeight: 700, color: 'var(--cyan)', marginBottom: '6px' }}>
              {result.classification?.toUpperCase() || 'UNKNOWN'}
            </div>
            {result.details && (
              <div style={{ fontSize: '12px', color: 'var(--slate-400)', fontFamily: "'JetBrains Mono', monospace" }}>
                Session: {result.session_id?.slice(0, 12)}...
              </div>
            )}
          </div>
        )}
      </div>
    )
  }