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
