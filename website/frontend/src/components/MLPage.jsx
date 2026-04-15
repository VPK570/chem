import { useState, useEffect } from 'react'
import { fetchMLHealth, fetchMLInfo, retrainModels, fetchMLStatus } from '../api'
import { useSensor } from '../context/SensorContext'
import ControlPanel from './ControlPanel'

export default function MLPage() {
  const { analysisResult } = useSensor()
  const [health, setHealth] = useState(null)
  const [modelInfo, setModelInfo] = useState(null)
  const [retraining, setRetraining] = useState(false)
  const [sessions, setSessions] = useState([])
  const [error, setError] = useState(null)
  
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
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Header */}
      <div className="glass-card" style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        padding: '18px 22px'
      }}>
        <h2 style={{ 
          fontSize: '20px', 
          fontWeight: 600, 
          margin: 0,
          color: 'var(--slate-200)',
          fontFamily: "'DM Sans', sans-serif"
        }}>
          ◆ Anomaly Detection
        </h2>
        <button
          onClick={handleRetrain}
          disabled={retraining}
          className="glass-button"
          style={{
            padding: '10px 20px',
            fontSize: '14px',
            display: 'flex',
            alignItems: 'center',
            gap: '8px'
          }}
        >
          {retraining ? '◌ Training...' : '◆ Retrain Models'}
        </button>
      </div>

      {/* Training Parameters */}
      <div className="glass-card" style={{ padding: '22px' }}>
        <h3 className="label" style={{ marginBottom: '16px' }}>
          Training Parameters
        </h3>
        <div style={{ display: 'flex', gap: '32px', flexWrap: 'wrap' }}>
          <div>
            <label style={{ 
              fontSize: '13px', 
              color: 'var(--slate-400)', 
              display: 'block', 
              marginBottom: '8px',
              fontFamily: "'DM Sans', sans-serif"
            }}>
              Dilution Levels (%)
            </label>
            <input
              type="text"
              value={dilutionLevels.join(', ')}
              onChange={(e) => setDilutionLevels(e.target.value.split(',').map(n => parseFloat(n.trim()) || 0))}
              placeholder="0, 5, 10"
              className="glass-input"
              style={{ width: '180px' }}
            />
            <p style={{ fontSize: '12px', color: 'var(--slate-500)', marginTop: '6px', margin: 0 }}>
              Comma-separated: 0 = pure, 5 = 5% diluted
            </p>
          </div>
          <div>
            <label style={{ 
              fontSize: '13px', 
              color: 'var(--slate-400)', 
              display: 'block', 
              marginBottom: '8px',
              fontFamily: "'DM Sans', sans-serif"
            }}>
              Base Conductivity (μS/cm)
            </label>
            <input
              type="number"
              value={baseConductivity}
              onChange={(e) => setBaseConductivity(parseFloat(e.target.value) || 1800)}
              className="glass-input"
              style={{ width: '140px' }}
            />
            <p style={{ fontSize: '12px', color: 'var(--slate-500)', marginTop: '6px', margin: 0 }}>
              Conductivity of 100% concentration
            </p>
          </div>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="glass-card" style={{
          padding: '14px 18px',
          borderLeft: '3px solid var(--coral)'
        }}>
          <div style={{ color: 'var(--coral)', fontSize: '14px', fontFamily: "'JetBrains Mono', monospace" }}>
            {error}
          </div>
        </div>
      )}

      {/* Status Row */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
        gap: '16px'
      }}>
        {/* ML Service Status */}
        <div className="glass-card" style={{ padding: '20px' }}>
          <h3 className="label" style={{ marginBottom: '16px' }}>
            ML Service
          </h3>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <span className={`status-dot ${isConnected ? 'ready' : 'disconnected'}`} />
            <span style={{ 
              fontSize: '16px', 
              fontWeight: 500,
              color: isConnected ? 'var(--emerald)' : 'var(--coral)'
            }}>
              {isConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
          <p style={{ 
            fontSize: '13px', 
            color: 'var(--slate-500)', 
            marginTop: '10px', 
            margin: 0,
            fontFamily: "'JetBrains Mono', monospace"
          }}>
            {health?.ml_service_url || 'ml-service:8001'}
          </p>
        </div>

        {/* Model Info */}
        <div className="glass-card" style={{ padding: '20px' }}>
          <h3 className="label" style={{ marginBottom: '16px' }}>
            Model Status
          </h3>
          {isLoaded ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--slate-500)' }}>Status</span>
                <span style={{ fontWeight: 600, color: 'var(--emerald)' }}>Trained</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--slate-500)' }}>Trained</span>
                <span>{modelInfo?.trained_date ? new Date(modelInfo.trained_date).toLocaleDateString() : 'N/A'}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--slate-500)' }}>Features</span>
                <span style={{ fontFamily: "'JetBrains Mono', monospace" }}>{modelInfo?.n_features || 6}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--slate-500)' }}>LOF Threshold</span>
                <span style={{ fontFamily: "'JetBrains Mono', monospace", color: 'var(--cyan)' }}>
                  {modelInfo?.thresholds?.lof?.toFixed(3) || 'N/A'}
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--slate-500)' }}>OC-SVM</span>
                <span style={{ fontFamily: "'JetBrains Mono', monospace", color: 'var(--cyan)' }}>
                  {modelInfo?.thresholds?.ocsvm?.toFixed(3) || 'N/A'}
                </span>
              </div>
            </div>
          ) : (
            <div style={{ textAlign: 'center', padding: '16px 0' }}>
              <p style={{ color: 'var(--slate-500)', marginBottom: '14px' }}>
                No trained models
              </p>
              <button
                onClick={handleRetrain}
                disabled={retraining}
                className="glass-button"
                style={{ padding: '10px 20px' }}
              >
                Train Models
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Models Available */}
      {isLoaded && modelInfo?.models_available && (
        <div className="glass-card" style={{ padding: '20px' }}>
          <h3 className="label" style={{ marginBottom: '16px' }}>
            Available Models
          </h3>
          <div style={{ display: 'flex', gap: '14px', flexWrap: 'wrap' }}>
            <div style={{
              padding: '14px 20px',
              background: modelInfo.models_available.lof ? 'rgba(52, 211, 153, 0.1)' : 'rgba(248, 113, 113, 0.1)',
              borderRadius: '10px',
              border: `1px solid ${modelInfo.models_available.lof ? 'var(--emerald)' : 'var(--coral)'}`
            }}>
              <span style={{ fontWeight: 600, color: modelInfo.models_available.lof ? 'var(--emerald)' : 'var(--coral)' }}>
                LOF {modelInfo.models_available.lof ? '◆' : '○'}
              </span>
            </div>
            <div style={{
              padding: '14px 20px',
              background: modelInfo.models_available.ocsvm ? 'rgba(52, 211, 153, 0.1)' : 'rgba(248, 113, 113, 0.1)',
              borderRadius: '10px',
              border: `1px solid ${modelInfo.models_available.ocsvm ? 'var(--emerald)' : 'var(--coral)'}`
            }}>
              <span style={{ fontWeight: 600, color: modelInfo.models_available.ocsvm ? 'var(--emerald)' : 'var(--coral)' }}>
                OC-SVM {modelInfo.models_available.ocsvm ? '◆' : '○'}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Training Data Summary */}
      <div className="glass-card" style={{ padding: '20px' }}>
        <h3 className="label" style={{ marginBottom: '16px' }}>
          Training Data
        </h3>
        <div style={{ display: 'flex', gap: '40px' }}>
          <div>
            <span className="mono-data" style={{ fontSize: '28px', color: 'var(--cyan)' }}>
              {sessions.length}
            </span>
            <span style={{ marginLeft: '10px', color: 'var(--slate-500)', fontFamily: "'DM Sans', sans-serif" }}>
              Sessions
            </span>
          </div>
          <div>
            <span className="mono-data" style={{ fontSize: '28px', color: 'var(--amber)' }}>
              {sessions.reduce((sum, s) => sum + (s.reading_count || 0), 0)}
            </span>
            <span style={{ marginLeft: '10px', color: 'var(--slate-500)', fontFamily: "'DM Sans', sans-serif" }}>
              Readings
            </span>
          </div>
        </div>
        {sessions.length > 0 && (
          <div style={{ marginTop: '16px', paddingTop: '16px', borderTop: '1px solid var(--glass-border)' }}>
            <p style={{ fontSize: '13px', color: 'var(--slate-500)', margin: 0, fontFamily: "'JetBrains Mono', monospace" }}>
              Latest: {sessions[0]?.id} ({sessions[0]?.reading_count || 0} readings)
            </p>
          </div>
        )}
      </div>

      {/* Control Panel */}
      <ControlPanel />

      {/* Analysis Results - shown after test mode completes */}
      {analysisResult && (
        <div className="glass-card" style={{ 
          padding: '20px',
          border: `1px solid ${
            analysisResult.classification === 'normal' ? 'rgba(52, 211, 153, 0.3)' :
            analysisResult.classification === 'insufficient_data' ? 'rgba(251, 191, 36, 0.3)' :
            analysisResult.classification === 'abnormal' ? 'rgba(248, 113, 113, 0.3)' :
            'rgba(100, 116, 139, 0.3)'
          }`,
          background: analysisResult.classification === 'normal' ? 'rgba(52, 211, 153, 0.05)' :
                     analysisResult.classification === 'insufficient_data' ? 'rgba(251, 191, 36, 0.05)' :
                     analysisResult.classification === 'abnormal' ? 'rgba(248, 113, 113, 0.05)' :
                     'rgba(100, 116, 139, 0.05)'
        }}>
          <h3 className="label" style={{ 
            marginBottom: '16px', 
            color: analysisResult.classification === 'normal' ? 'var(--emerald)' :
                   analysisResult.classification === 'insufficient_data' ? 'var(--amber)' :
                   analysisResult.classification === 'abnormal' ? 'var(--coral)' :
                   'var(--slate-400)'
          }}>
            {analysisResult.classification === 'insufficient_data' ? '⚠ Insufficient Data' :
             analysisResult.classification === 'normal' ? '◆ Analysis Result' :
             analysisResult.classification === 'abnormal' ? '✷ Abnormal Detected' :
             '◆ Latest Analysis Result'}
          </h3>
          
          {/* Error message for insufficient_data */}
          {analysisResult.classification === 'insufficient_data' && (
            <div style={{ 
              marginBottom: '16px',
              padding: '12px',
              background: 'rgba(251, 191, 36, 0.1)',
              borderRadius: '8px'
            }}>
              <div style={{ 
                fontSize: '16px', 
                fontWeight: 600, 
                color: 'var(--amber)',
                marginBottom: '8px'
              }}>
                NEEDS MORE DATA
              </div>
              <div style={{ 
                fontSize: '13px', 
                color: 'var(--slate-400)',
                fontFamily: "'JetBrains Mono', monospace"
              }}>
                {analysisResult.message || 'Need at least 50 readings for analysis'}
              </div>
              {analysisResult.details?.readings_count && (
                <div style={{ 
                  marginTop: '8px',
                  fontSize: '12px', 
                  color: 'var(--amber)',
                  fontFamily: "'JetBrains Mono', monospace"
                }}>
                  Collected: {analysisResult.details.readings_count} · Required: {analysisResult.details.required || 50}+
                </div>
              )}
            </div>
          )}
          
          {/* Normal results display */}
          {analysisResult.classification !== 'insufficient_data' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ color: 'var(--slate-500)' }}>Classification</span>
                <span style={{ 
                  fontSize: '18px', 
                  fontWeight: 700, 
                  color: analysisResult.classification === 'normal' ? 'var(--emerald)' : 'var(--coral)'
                }}>
                  {analysisResult.classification?.toUpperCase() || 'UNKNOWN'}
                </span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <span style={{ color: 'var(--slate-500)' }}>Session</span>
                <span style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: '13px' }}>
                  {analysisResult.session_id}
                </span>
              </div>
              {analysisResult.details && (
                <>
                  {analysisResult.details.lof_score !== undefined && (
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: 'var(--slate-500)' }}>LOF Score</span>
                      <span style={{ fontFamily: "'JetBrains Mono', monospace", color: 'var(--cyan)' }}>
                        {analysisResult.details.lof_score?.toFixed(4)}
                      </span>
                    </div>
                  )}
                  {analysisResult.details.lof_decision && (
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: 'var(--slate-500)' }}>LOF Decision</span>
                      <span style={{ color: analysisResult.details.lof_decision === 'Normal' ? 'var(--emerald)' : 'var(--coral)' }}>
                        {analysisResult.details.lof_decision}
                      </span>
                    </div>
                  )}
                  {analysisResult.details.ocsvm_score !== undefined && (
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: 'var(--slate-500)' }}>OC-SVM Score</span>
                      <span style={{ fontFamily: "'JetBrains Mono', monospace", color: 'var(--cyan)' }}>
                        {analysisResult.details.ocsvm_score?.toFixed(4)}
                      </span>
                    </div>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      )}

      {/* Feature Info */}
      {isLoaded && modelInfo?.feature_names && (
        <div className="glass-card" style={{ padding: '20px' }}>
          <h3 className="label" style={{ marginBottom: '14px' }}>
            Features
          </h3>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
            {modelInfo.feature_names.map((name, i) => (
              <span key={i} className="feature-tag">
                {name}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* How It Works */}
      <div className="glass-card" style={{ 
        padding: '20px', 
        fontSize: '14px', 
        color: 'var(--slate-400)',
        lineHeight: 1.7
      }}>
        <h3 className="label" style={{ marginBottom: '14px' }}>
          How It Works
        </h3>
        <ol style={{ margin: 0, paddingLeft: '20px' }}>
          <li style={{ marginBottom: '8px' }}>ESP32 collects sensor readings (conductivity, temperature, humidity)</li>
          <li style={{ marginBottom: '8px' }}>60 readings → 7 features including dilution_pct</li>
          <li style={{ marginBottom: '8px' }}>Dilution labels (0%, 5%, 10%) train normal baseline</li>
          <li style={{ marginBottom: '8px' }}>LOF + OC-SVM classify Normal/Abnormal</li>
          <li style={{ marginBottom: '8px' }}>Thresholds tuned for FPR &lt; 10%</li>
          <li>Retrain to update with new training data</li>
        </ol>
      </div>
    </div>
  )
}