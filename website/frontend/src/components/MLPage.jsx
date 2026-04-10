import { useState, useEffect } from 'react'
import { fetchMLHealth, fetchMLInfo, retrainModels, fetchMLStatus } from '../api'
import ControlPanel from './ControlPanel'

export default function MLPage() {
  const [health, setHealth] = useState(null)
  const [modelInfo, setModelInfo] = useState(null)
  const [lastPrediction, setLastPrediction] = useState(null)
  const [retraining, setRetraining] = useState(false)
  const [sessions, setSessions] = useState([])
  const [error, setError] = useState(null)
  
  // Training parameters
  const [dilutionLevels, setDilutionLevels] = useState([0, 5, 10])
  const [baseConductivity, setBaseConductivity] = useState(1800)

  useEffect(() => {
    loadData()
    const interval = setInterval(loadData, 10000)
    return () => clearInterval(interval)
  }, [])

  async function loadData() {
    try {
      const healthData = await fetchMLHealth()
      setHealth(healthData)
      
      if (healthData.models_loaded) {
        const info = await fetchMLInfo()
        setModelInfo(info)
      }
      
      // Get sessions count
      const sessionsRes = await fetch('/api/sessions').then(r => r.json())
      setSessions(sessionsRes.sessions || [])
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleRetrain() {
    setRetraining(true)
    setError(null)
    try {
      await retrainModels()
      await loadData()
    } catch (err) {
      setError(err.message)
    } finally {
      setRetraining(false)
    }
  }

  const isConnected = health?.status === 'ready'
  const isLoaded = modelInfo?.loaded

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* Header */}
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center'
      }}>
        <h2 style={{ fontSize: '20px', fontWeight: 600, margin: 0 }}>
          ML Anomaly Detection
        </h2>
        <button
          onClick={handleRetrain}
          disabled={retraining}
          style={{
            padding: '10px 20px',
            background: retraining ? 'var(--border)' : 'var(--blue)',
            color: 'white',
            border: 'none',
            borderRadius: '6px',
            fontSize: '14px',
            cursor: retraining ? 'not-allowed' : 'pointer',
            opacity: retraining ? 0.7 : 1,
            display: 'flex',
            alignItems: 'center',
            gap: '8px'
          }}
        >
          {retraining ? '⏳ Retraining...' : '🔄 Retrain Models'}
        </button>
      </div>

      {/* Training Parameters */}
      <div style={{
        background: 'var(--bg-card)',
        border: '1px solid var(--border)',
        borderRadius: '8px',
        padding: '20px'
      }}>
        <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-secondary)' }}>
          Training Parameters
        </h3>
        <div style={{ display: 'flex', gap: '24px', flexWrap: 'wrap' }}>
          <div>
            <label style={{ fontSize: '13px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>
              Dilution Levels (%)
            </label>
            <input
              type="text"
              value={dilutionLevels.join(', ')}
              onChange={(e) => setDilutionLevels(e.target.value.split(',').map(n => parseFloat(n.trim()) || 0))}
              placeholder="0, 5, 10"
              style={{
                padding: '8px 12px',
                background: 'var(--bg)',
                border: '1px solid var(--border)',
                borderRadius: '6px',
                color: 'var(--text)',
                fontSize: '14px',
                width: '150px'
              }}
            />
            <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px', margin: 0 }}>
              Comma-separated: 0 = pure, 5 = 5% diluted, etc.
            </p>
          </div>
          <div>
            <label style={{ fontSize: '13px', color: 'var(--text-secondary)', display: 'block', marginBottom: '4px' }}>
              Base Conductivity (μS/cm)
            </label>
            <input
              type="number"
              value={baseConductivity}
              onChange={(e) => setBaseConductivity(parseFloat(e.target.value) || 1800)}
              style={{
                padding: '8px 12px',
                background: 'var(--bg)',
                border: '1px solid var(--border)',
                borderRadius: '6px',
                color: 'var(--text)',
                fontSize: '14px',
                width: '120px'
              }}
            />
            <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: '4px', margin: 0 }}>
              Conductivity of 100% concentration syrup
            </p>
          </div>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div style={{
          padding: '12px 16px',
          background: 'rgba(255, 82, 82, 0.15)',
          border: '1px solid var(--red)',
          borderRadius: '8px',
          color: 'var(--red)',
          fontSize: '14px'
        }}>
          Error: {error}
        </div>
      )}

      {/* Status Row */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
        gap: '16px'
      }}>
        {/* ML Service Status */}
        <div style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: '8px',
          padding: '20px'
        }}>
          <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-secondary)' }}>
            ML Service Status
          </h3>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{
              width: '12px',
              height: '12px',
              borderRadius: '50%',
              background: isConnected ? 'var(--green)' : 'var(--red)'
            }} />
            <span style={{ fontSize: '16px', fontWeight: 500 }}>
              {isConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
          <p style={{ fontSize: '13px', color: 'var(--text-secondary)', marginTop: '8px', margin: 0 }}>
            {health?.ml_service_url || 'http://ml-service:8001'}
          </p>
        </div>

        {/* Model Info */}
        <div style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: '8px',
          padding: '20px'
        }}>
          <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-secondary)' }}>
            Model Information
          </h3>
          {isLoaded ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Status</span>
                <span style={{ fontWeight: 500, color: 'var(--green)' }}>Trained</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Trained Date</span>
                <span>{modelInfo?.trained_date ? new Date(modelInfo.trained_date).toLocaleDateString() : 'N/A'}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>Features</span>
                <span>{modelInfo?.n_features || 6}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>LOF Threshold</span>
                <span>{modelInfo?.thresholds?.lof?.toFixed(3) || 'N/A'}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--text-secondary)' }}>OC-SVM Threshold</span>
                <span>{modelInfo?.thresholds?.ocsvm?.toFixed(3) || 'N/A'}</span>
              </div>
            </div>
          ) : (
            <div style={{ textAlign: 'center', padding: '20px 0' }}>
              <p style={{ color: 'var(--text-secondary)', marginBottom: '12px' }}>
                Models not trained yet
              </p>
              <button
                onClick={handleRetrain}
                disabled={retraining}
                style={{
                  padding: '8px 16px',
                  background: 'var(--blue)',
                  color: 'white',
                  border: 'none',
                  borderRadius: '6px',
                  cursor: 'pointer'
                }}
              >
                Train Models
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Models Available */}
      {isLoaded && modelInfo?.models_available && (
        <div style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: '8px',
          padding: '20px'
        }}>
          <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-secondary)' }}>
            Available Models
          </h3>
          <div style={{ display: 'flex', gap: '16px' }}>
            <div style={{
              padding: '12px 16px',
              background: modelInfo.models_available.lof ? 'rgba(82, 204, 82, 0.15)' : 'rgba(255, 82, 82, 0.15)',
              borderRadius: '6px',
              border: `1px solid ${modelInfo.models_available.lof ? 'var(--green)' : 'var(--red)'}`
            }}>
              <span style={{ fontWeight: 500 }}>LOF</span>
              <span style={{ marginLeft: '8px', color: modelInfo.models_available.lof ? 'var(--green)' : 'var(--red)' }}>
                {modelInfo.models_available.lof ? '✓' : '✗'}
              </span>
            </div>
            <div style={{
              padding: '12px 16px',
              background: modelInfo.models_available.ocsvm ? 'rgba(82, 204, 82, 0.15)' : 'rgba(255, 82, 82, 0.15)',
              borderRadius: '6px',
              border: `1px solid ${modelInfo.models_available.ocsvm ? 'var(--green)' : 'var(--red)'}`
            }}>
              <span style={{ fontWeight: 500 }}>One-Class SVM</span>
              <span style={{ marginLeft: '8px', color: modelInfo.models_available.ocsvm ? 'var(--green)' : 'var(--red)' }}>
                {modelInfo.models_available.ocsvm ? '✓' : '✗'}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Training Data Summary */}
      <div style={{
        background: 'var(--bg-card)',
        border: '1px solid var(--border)',
        borderRadius: '8px',
        padding: '20px'
      }}>
        <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-secondary)' }}>
          Training Data Summary
        </h3>
        <div style={{ display: 'flex', gap: '32px' }}>
          <div>
            <span style={{ fontSize: '24px', fontWeight: 600 }}>{sessions.length}</span>
            <span style={{ marginLeft: '8px', color: 'var(--text-secondary)' }}>Sessions</span>
          </div>
          <div>
            <span style={{ fontSize: '24px', fontWeight: 600 }}>
              {sessions.reduce((sum, s) => sum + (s.reading_count || 0), 0)}
            </span>
            <span style={{ marginLeft: '8px', color: 'var(--text-secondary)' }}>Total Readings</span>
          </div>
        </div>
        {sessions.length > 0 && (
          <div style={{ marginTop: '16px', paddingTop: '16px', borderTop: '1px solid var(--border)' }}>
            <p style={{ fontSize: '13px', color: 'var(--text-secondary)', margin: 0 }}>
              Latest session: {sessions[0]?.id} ({sessions[0]?.reading_count || 0} readings)
            </p>
          </div>
        )}
      </div>

      {/* Control Panel - Start/Stop Collection */}
      <ControlPanel />

      {/* Feature Info */}
      {isLoaded && modelInfo?.feature_names && (
        <div style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: '8px',
          padding: '20px'
        }}>
          <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text-secondary)' }}>
            Features Used
          </h3>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
            {modelInfo.feature_names.map((name, i) => (
              <span key={i} style={{
                padding: '6px 12px',
                background: 'var(--bg)',
                borderRadius: '4px',
                fontSize: '13px',
                fontFamily: 'monospace'
              }}>
                {name}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Quick Guide */}
      <div style={{
        background: 'var(--bg-card)',
        border: '1px solid var(--border)',
        borderRadius: '8px',
        padding: '20px',
        fontSize: '14px',
        color: 'var(--text-secondary)',
        lineHeight: 1.6
      }}>
        <h3 style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px', color: 'var(--text)', margin: 0 }}>
          How It Works
        </h3>
        <ol style={{ margin: 0, paddingLeft: '20px' }}>
          <li>ESP32 collects sensor readings (conductivity, temperature, humidity)</li>
          <li>60 readings are aggregated into 7 features including dilution_pct</li>
          <li>Dilution parameter (0%, 5%, 10%, etc.) trains the model to recognize normal dilution levels</li>
          <li>LOF and One-Class SVM models classify as Normal or Abnormal</li>
          <li>Thresholds tuned for FPR &lt; 10% (fewer false alarms)</li>
          <li>Click "Retrain Models" to update with new data and dilution settings</li>
        </ol>
      </div>
    </div>
  )
}
