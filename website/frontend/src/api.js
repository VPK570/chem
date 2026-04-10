import axios from 'axios'

const api = axios.create({
  baseURL: '/api'
})

export const fetchStatus = () => api.get('/status').then(r => r.data)

export const fetchSessions = () => api.get('/sessions').then(r => r.data)

export const fetchSessionReadings = (sessionId, limit = 200, offset = 0) =>
  api.get(`/sessions/${sessionId}/readings`, {
    params: { limit, offset }
  }).then(r => r.data)

export const fetchLogs = (limit = 100, level = null) => {
  const params = { limit }
  if (level) params.level = level
  return api.get('/logs', { params }).then(r => r.data)
}

export const fetchLogsPaginated = (limit = 50, offset = 0, level = null, source = null, search = null) => {
  const params = { limit, offset }
  if (level) params.level = level
  if (source) params.source = source
  if (search) params.search = search
  return api.get('/logs', { params }).then(r => r.data)
}

export const runSqlQuery = (sql) => {
  return api.post('/db/query', { sql }).then(r => r.data)
}

export const fetchTableInfo = () => {
  return api.get('/db/tables').then(r => r.data)
}

export const createSession = (label = null, deviceId = null) => {
  return api.post('/sessions', { label, device_id: deviceId }).then(r => r.data)
}

// ML Service APIs
export const fetchMLHealth = () => api.get('/ml/health').then(r => r.data)

export const fetchMLInfo = () => api.get('/models/info').then(r => r.data)

export const retrainModels = () => api.post('/ml/retrain').then(r => r.data)

export const fetchMLStatus = () => fetchMLHealth().then(r => r.status)

// Control Panel APIs
export const fetchControlStatus = () => api.get('/control/status').then(r => r.data)

export const fetchCollectionStatus = () => api.get('/control/collection/status').then(r => r.data)

export const startCollection = ({ mode, duration, dilution_pct, concentration_pct, label }) => {
  return api.post('/control/start', {
    mode,
    duration,
    dilution_pct,
    concentration_pct,
    label
  }).then(r => r.data)
}

export const stopCollection = () => api.post('/control/stop').then(r => r.data)
