import { useState, useEffect, useCallback } from 'react'
import { fetchLogsPaginated } from '../api'

export default function LogsPage() {
  const [logs, setLogs] = useState([])
  const [total, setTotal] = useState(0)
  const [limit] = useState(50)
  const [offset, setOffset] = useState(0)
  const [level, setLevel] = useState('')
  const [source, setSource] = useState('')
  const [search, setSearch] = useState('')
  const [autoRefresh, setAutoRefresh] = useState(false)
  const [loading, setLoading] = useState(false)

  const loadLogs = useCallback(async () => {
    setLoading(true)
    try {
      const data = await fetchLogsPaginated(limit, offset, level || null, source || null, search || null)
      setLogs(data.logs || [])
      setTotal(data.total || 0)
    } catch (e) {
      console.error('Failed to load logs:', e)
    } finally {
      setLoading(false)
    }
  }, [limit, offset, level, source, search])

  useEffect(() => {
    loadLogs()
  }, [loadLogs])

  useEffect(() => {
    if (!autoRefresh) return
    const interval = setInterval(loadLogs, 5000)
    return () => clearInterval(interval)
  }, [autoRefresh, loadLogs])

  useEffect(() => {
    setOffset(0)
  }, [level, source, search])

  const handlePrev = () => setOffset(o => Math.max(0, o - limit))
  const handleNext = () => setOffset(o => o + limit)

  const totalPages = Math.ceil(total / limit)
  const currentPage = Math.floor(offset / limit) + 1

  const getLevelClass = (lvl) => lvl || 'INFO'

  const exportCsv = () => {
    if (!logs.length) return
    const headers = ['ID', 'Created At', 'Level', 'Source', 'Message']
    const rows = logs.map(l => [
      l.id,
      l.created_at,
      l.level,
      l.source,
      l.message?.replace(/"/g, '""')
    ].map(v => `"${v}"`).join(','))
    const csv = [headers.join(','), ...rows].join('\n')
    const blob = new Blob([csv], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `logs_${new Date().toISOString().slice(0,10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
      {/* Filters */}
      <div className="glass-card" style={{
        display: 'flex',
        gap: '12px',
        flexWrap: 'wrap',
        alignItems: 'center',
        padding: '14px 18px'
      }}>
        <select
          value={level}
          onChange={e => setLevel(e.target.value)}
          className="glass-input"
          style={{ width: '140px', cursor: 'pointer' }}
        >
          <option value="">All Levels</option>
          <option value="INFO">INFO</option>
          <option value="WARNING">WARNING</option>
          <option value="ERROR">ERROR</option>
          <option value="DEBUG">DEBUG</option>
        </select>

        <input
          type="text"
          placeholder="Search messages..."
          value={search}
          onChange={e => setSearch(e.target.value)}
          className="glass-input"
          style={{ width: '200px' }}
        />

        <label style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          fontSize: '13px',
          color: 'var(--slate-400)',
          cursor: 'pointer',
          fontFamily: "'DM Sans', sans-serif"
        }}>
          <input
            type="checkbox"
            checked={autoRefresh}
            onChange={e => setAutoRefresh(e.target.checked)}
            style={{ accentColor: 'var(--cyan)' }}
          />
          Auto-refresh
        </label>

        <button
          onClick={exportCsv}
          style={{
            marginLeft: 'auto',
            padding: '8px 16px',
            borderRadius: '8px',
            border: '1px solid var(--glass-border)',
            background: 'transparent',
            color: 'var(--slate-400)',
            fontSize: '13px',
            cursor: 'pointer',
            fontFamily: "'DM Sans', sans-serif",
            transition: 'all 0.2s ease'
          }}
          onMouseEnter={(e) => {
            e.target.style.borderColor = 'var(--cyan)'
            e.target.style.color = 'var(--cyan)'
          }}
          onMouseLeave={(e) => {
            e.target.style.borderColor = 'var(--glass-border)'
            e.target.style.color = 'var(--slate-400)'
          }}
        >
          Export CSV
        </button>
      </div>

      {/* Table */}
      <div className="glass-card" style={{ overflow: 'hidden' }}>
        <div style={{
          padding: '12px 18px',
          borderBottom: '1px solid var(--glass-border)',
          fontSize: '13px',
          color: 'var(--slate-400)',
          fontFamily: "'DM Sans', sans-serif"
        }}>
          Showing {Math.min(offset + 1, total)}–{Math.min(offset + limit, total)} of {total} logs
        </div>

        <div style={{ maxHeight: '600px', overflowY: 'auto' }}>
          <table className="glass-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Level</th>
                <th>Source</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={4} style={{ padding: '32px', textAlign: 'center', color: 'var(--slate-500)' }}>
                    Loading...
                  </td>
                </tr>
              ) : logs.length === 0 ? (
                <tr>
                  <td colSpan={4} style={{ padding: '32px', textAlign: 'center', color: 'var(--slate-500)' }}>
                    No logs found
                  </td>
                </tr>
              ) : (
                logs.map((log, i) => (
                  <tr key={log.id || i}>
                    <td style={{ color: 'var(--slate-500)', whiteSpace: 'nowrap', fontFamily: "'JetBrains Mono', monospace", fontSize: '12px' }}>
                      {log.created_at ? new Date(log.created_at).toLocaleString() : '—'}
                    </td>
                    <td>
                      <span className={`level-badge ${getLevelClass(log.level)}`}>
                        {log.level || 'INFO'}
                      </span>
                    </td>
                    <td style={{ color: 'var(--slate-500)' }}>
                      {log.source || '—'}
                    </td>
                    <td style={{ color: 'var(--slate-300)' }}>
                      {log.message || '—'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Pagination */}
      <div style={{
        display: 'flex',
        gap: '12px',
        justifyContent: 'center',
        alignItems: 'center'
      }}>
        <button
          onClick={handlePrev}
          disabled={offset === 0}
          className="glass-button"
          style={{
            padding: '8px 16px',
            fontSize: '13px',
            background: offset === 0 ? 'var(--slate-500)' : 'var(--cyan)',
            opacity: offset === 0 ? 0.5 : 1
          }}
        >
          Previous
        </button>
        <span style={{ fontSize: '13px', color: 'var(--slate-400)', fontFamily: "'DM Sans', sans-serif" }}>
          Page {currentPage} of {totalPages}
        </span>
        <button
          onClick={handleNext}
          disabled={offset + limit >= total}
          className="glass-button"
          style={{
            padding: '8px 16px',
            fontSize: '13px',
            background: offset + limit >= total ? 'var(--slate-500)' : 'var(--cyan)',
            opacity: offset + limit >= total ? 0.5 : 1
          }}
        >
          Next
        </button>
      </div>
    </div>
  )
}