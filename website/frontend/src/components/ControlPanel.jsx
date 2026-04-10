import { useState, useEffect, useRef } from 'react'
import { fetchStatus, fetchControlStatus, startCollection, stopCollection, fetchCollectionStatus } from '../api'

export default function ControlPanel() {
  const [mode, setMode] = useState('training') // 'training' or 'test'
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
    // Initial load
    loadStatus()
    loadCollectionStatus()
    
    // Poll for status and collection progress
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
      
      // If collection ended, get result
      if (!cs.is_collecting && cs.progress > 0) {
        // Collection completed - this is a good time to refresh
        if (cs.progress >= (cs.target_duration || 60)) {
          // Collection complete!
          if (mode === 'test') {
            // For test mode, auto-predict
            // This would be triggered by backend automatically
          }
        }
      }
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
        
        // Start progress tracking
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

  const isConnected = status.esp32_status === 'connected'
  const isDisabled = !isConnected || loading

  return (
    <div style={{
      background: 'var(--bg-card)',
      border: '1px solid var(--border)',
      borderRadius: '8px',
      padding: '20px'
    }}>
      <h3 style={{ fontSize: '16px', fontWeight: 600, marginBottom: '16px' }}>
        Sensor Control
      </h3>
      
      {/* Connection Status */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '8px',
        marginBottom: '16px',
        padding: '8px 12px',
        background: isConnected ? 'rgba(82, 204, 82, 0.1)' : 'rgba(255, 82, 82, 0.1)',
        borderRadius: '6px'
      }}>
        <div style={{
          width: '10px',
          height: '10px',
          borderRadius: '50%',
          background: isConnected ? 'var(--green)' : 'var(--red)'
        }} />
        <span style={{ fontSize: '14px', color: isConnected ? 'var(--green)' : 'var(--red)' }}>
          ESP32: {status.esp32_status}
        </span>
        {!isConnected && (
          <span style={{ fontSize: '12px', color: 'var(--text-secondary)', marginLeft: 'auto' }}>
            Waiting for reconnection...
          </span>
        )}
      </div>

      {/* Mode Selector */}
      <div style={{ marginBottom: '16px' }}>
        <label style={{ fontSize: '13px', color: 'var(--text-secondary)', display: 'block', marginBottom: '8px' }}>
          Mode
        </label>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button
            onClick={() => setMode('training')}
            disabled={isCollecting || isDisabled}
            style={{
              flex: 1,
              padding: '10px 16px',
              background: mode === 'training' ? 'var(--blue)' : 'var(--bg)',
              color: mode === 'training' ? 'white' : 'var(--text)',
              border: `1px solid ${mode === 'training' ? 'var(--blue)' : 'var(--border)'}`,
              borderRadius: '6px',
              cursor: isCollecting || isDisabled ? 'not-allowed' : 'pointer',
              opacity: isCollecting || isDisabled ? 0.6 : 1
            }}
          >
            📚 Training
          </button>
          <button
            onClick={() => setMode('test')}
            disabled={isCollecting || isDisabled}
            style={{
              flex: 1,
              padding: '10px 16px',
              background: mode === 'test' ? 'var(--blue)' : 'var(--bg)',
              color: mode === 'test' ? 'white' : 'var(--text)',
              border: `1px solid ${mode === 'test' ? 'var(--blue)' : 'var(--border)'}`,
              borderRadius: '6px',
              cursor: isCollecting || isDisabled ? 'not-allowed' : 'pointer',
              opacity: isCollecting || isDisabled ? 0.6 : 1
            }}
          >
            🔬 Test / Analyze
          </button>
        </div>
      </div>

      {/* Duration Slider */}
      <div style={{ marginBottom: '16px' }}>
        <label style={{ fontSize: '13px', color: 'var(--text-secondary)', display: 'block', marginBottom: '8px' }}>
          Duration: {duration} seconds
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
            opacity: isCollecting || isDisabled ? 0.6 : 1
          }}
        />
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: 'var(--text-secondary)' }}>
          <span>30s</span>
          <span>60s</span>
          <span>90s</span>
          <span>120s</span>
        </div>
      </div>

      {/* Dilution Input (only for training mode) */}
      {mode === 'training' && (
        <div style={{ marginBottom: '16px' }}>
          <label style={{ fontSize: '13px', color: 'var(--text-secondary)', display: 'block', marginBottom: '8px' }}>
            Dilution Level (for labeling)
          </label>
          <select
            value={dilution}
            onChange={(e) => setDilution(parseFloat(e.target.value))}
            disabled={isCollecting || isDisabled}
            style={{
              width: '100%',
              padding: '10px 12px',
              background: 'var(--bg)',
              border: '1px solid var(--border)',
              borderRadius: '6px',
              color: 'var(--text)',
              fontSize: '14px',
              cursor: isCollecting || isDisabled ? 'not-allowed' : 'pointer',
              opacity: isCollecting || isDisabled ? 0.6 : 1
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
        <div style={{ marginBottom: '16px' }}>
          <div style={{
            display: 'flex',
            justifyContent: 'space-between',
            fontSize: '13px',
            marginBottom: '4px'
          }}>
            <span>Collecting readings...</span>
            <span>{progress}s / {duration}s</span>
          </div>
          <div style={{
            height: '8px',
            background: 'var(--bg)',
            borderRadius: '4px',
            overflow: 'hidden'
          }}>
            <div style={{
              height: '100%',
              width: `${(progress / duration) * 100}%`,
              background: 'var(--blue)',
              transition: 'width 1s linear'
            }} />
          </div>
          <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '8px', margin: 0 }}>
            First 10 seconds will be discarded as transient
          </p>
        </div>
      )}

      {/* Start/Stop Button */}
      <button
        onClick={isCollecting ? handleStop : handleStart}
        disabled={isDisabled}
        style={{
          width: '100%',
          padding: '14px',
          background: isCollecting ? 'var(--red)' : (isDisabled ? 'var(--border)' : 'var(--blue)'),
          color: 'white',
          border: 'none',
          borderRadius: '6px',
          fontSize: '16px',
          fontWeight: 600,
          cursor: isDisabled ? 'not-allowed' : 'pointer',
          opacity: isDisabled ? 0.6 : 1,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '8px'
        }}
      >
        {loading ? (
          '⏳ Processing...'
        ) : isCollecting ? (
          '⏹ Stop Collection'
        ) : mode === 'training' ? (
          '▶ Start Training Collection'
        ) : (
          '▶ Analyze Sample'
        )}
      </button>

      {/* Error Display */}
      {error && (
        <div style={{
          marginTop: '12px',
          padding: '10px 12px',
          background: 'rgba(255, 82, 82, 0.15)',
          borderRadius: '6px',
          color: 'var(--red)',
          fontSize: '13px'
        }}>
          {error}
        </div>
      )}

      {/* Result Display (for test mode) */}
      {result && (
        <div style={{
          marginTop: '16px',
          padding: '16px',
          background: result.classification === 'normal' 
            ? 'rgba(82, 204, 82, 0.15)' 
            : 'rgba(255, 82, 82, 0.15)',
          border: `1px solid ${result.classification === 'normal' ? 'var(--green)' : 'var(--red)'}`,
          borderRadius: '8px'
        }}>
          <h4 style={{ 
            fontSize: '18px', 
            fontWeight: 600,
            color: result.classification === 'normal' ? 'var(--green)' : 'var(--red)',
            margin: '0 0 8px 0'
          }}>
            {result.classification === 'normal' ? '✓ Normal' : '⚠ Abnormal'}
          </h4>
          {result.lof_score !== undefined && (
            <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
              <div>LOF Score: {result.lof_score?.toFixed(3)}</div>
              <div>OC-SVM Score: {result.ocsvm_score?.toFixed(3)}</div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
