import { useState, useEffect, useRef } from 'react'
import { runSqlQuery, fetchTableInfo } from '../api'

const quickQueries = [
  { label: 'Last 20 readings', sql: 'SELECT * FROM readings ORDER BY timestamp DESC LIMIT 20' },
  { label: 'Active sessions', sql: "SELECT * FROM sessions WHERE status = 'active'" },
  { label: 'Error logs today', sql: "SELECT * FROM logs WHERE level = 'ERROR' AND created_at > datetime('now', '-1 day')" },
  { label: 'Count per level', sql: 'SELECT level, COUNT(*) as count FROM logs GROUP BY level' },
]

export default function DbExplorer() {
  const [tables, setTables] = useState([])
  const [expandedTable, setExpandedTable] = useState(null)
  const [query, setQuery] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)
  const [queryHistory, setQueryHistory] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem('queryHistory') || '[]')
    } catch {
      return []
    }
  })
  const textareaRef = useRef(null)

  useEffect(() => {
    fetchTableInfo().then(data => setTables(data.tables || [])).catch(console.error)
  }, [])

  const runQuery = async (sql = query) => {
    if (!sql.trim()) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const data = await runSqlQuery(sql)
      setResult(data)
      const newHistory = [sql, ...queryHistory.filter(q => q !== sql)].slice(0, 10)
      setQueryHistory(newHistory)
      localStorage.setItem('queryHistory', JSON.stringify(newHistory))
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setLoading(false)
    }
  }

  const handleKeyDown = e => {
    if (e.ctrlKey && e.key === 'Enter') {
      e.preventDefault()
      runQuery()
    }
  }

  const insertAtCursor = text => {
    const textarea = textareaRef.current
    if (!textarea) return
    const start = textarea.selectionStart
    const end = textarea.selectionEnd
    const newValue = query.slice(0, start) + text + query.slice(end)
    setQuery(newValue)
    setTimeout(() => {
      textarea.focus()
      textarea.setSelectionRange(start + text.length, start + text.length)
    }, 0)
  }

  const exportCsv = () => {
    if (!result?.rows?.length) return
    const headers = result.columns
    const csvRows = result.rows.map(row =>
      headers.map(h => {
        const val = row[h]
        return val === null ? '' : `"${String(val).replace(/"/g, '""')}"`
      }).join(',')
    )
    const csv = [headers.join(','), ...csvRows].join('\n')
    const blob = new Blob([csv], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'query_result.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '250px 1fr', gap: '20px', height: 'calc(100vh - 120px)' }}>
      {/* Schema Sidebar */}
      <div className="glass-card" style={{ padding: '16px', overflowY: 'auto' }}>
        <div style={{ 
          fontSize: '14px', 
          fontWeight: 600, 
          marginBottom: '16px',
          color: 'var(--slate-300)',
          fontFamily: "'DM Sans', sans-serif"
        }}>
          Schema
        </div>
        {tables.length === 0 ? (
          <div style={{ fontSize: '13px', color: 'var(--slate-500)' }}>Loading...</div>
        ) : (
          tables.map(table => (
            <div key={table.name} style={{ marginBottom: '4px' }}>
              <div
                onClick={() => setExpandedTable(expandedTable === table.name ? null : table.name)}
                style={{
                  padding: '8px 12px',
                  borderRadius: '8px',
                  cursor: 'pointer',
                  fontSize: '13px',
                  fontWeight: 500,
                  background: expandedTable === table.name ? 'rgba(34, 211, 238, 0.1)' : 'transparent',
                  color: expandedTable === table.name ? 'var(--cyan)' : 'var(--slate-400)',
                  fontFamily: "'JetBrains Mono', monospace",
                  transition: 'all 0.2s ease'
                }}
              >
                ▹ {table.name}
              </div>
              {expandedTable === table.name && (
                <div style={{ paddingLeft: '20px', marginTop: '4px' }}>
                  {table.columns.map(col => (
                    <div
                      key={col.name}
                      onClick={() => insertAtCursor(col.name)}
                      style={{
                        padding: '6px 10px',
                        fontSize: '12px',
                        color: 'var(--slate-500)',
                        cursor: 'pointer',
                        borderRadius: '6px',
                        fontFamily: "'JetBrains Mono', monospace",
                        transition: 'all 0.2s ease'
                      }}
                      onMouseEnter={(e) => {
                        e.target.style.background = 'rgba(34, 211, 238, 0.1)'
                        e.target.style.color = 'var(--cyan)'
                      }}
                      onMouseLeave={(e) => {
                        e.target.style.background = 'transparent'
                        e.target.style.color = 'var(--slate-500)'
                      }}
                    >
                      {col.name} <span style={{ color: 'var(--slate-500)', fontSize: '11px' }}>({col.type})</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      {/* Query Panel */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <div className="glass-card" style={{ padding: '16px' }}>
          <div style={{
            padding: '8px 14px',
            borderRadius: '8px',
            background: 'rgba(251, 191, 36, 0.1)',
            color: 'var(--amber)',
            fontSize: '12px',
            fontWeight: 500,
            marginBottom: '14px',
            display: 'inline-block',
            fontFamily: "'DM Sans', sans-serif"
          }}>
            ◆ SELECT queries only — no mutations
          </div>

          <textarea
            ref={textareaRef}
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="SELECT * FROM ..."
            className="glass-input"
            style={{
              width: '100%',
              minHeight: '120px',
              padding: '14px',
              borderRadius: '10px',
              fontFamily: "'JetBrains Mono', monospace",
              fontSize: '13px',
              resize: 'vertical',
              lineHeight: '1.5'
            }}
          />

          <div style={{ display: 'flex', gap: '8px', marginTop: '14px', flexWrap: 'wrap' }}>
            {quickQueries.map(q => (
              <button
                key={q.label}
                onClick={() => { setQuery(q.sql); runQuery(q.sql) }}
                style={{
                  padding: '6px 12px',
                  borderRadius: '8px',
                  border: '1px solid var(--glass-border)',
                  background: 'transparent',
                  color: 'var(--slate-400)',
                  fontSize: '12px',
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
                {q.label}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '12px', marginTop: '14px', alignItems: 'center' }}>
            <button
              onClick={() => runQuery()}
              disabled={loading || !query.trim()}
              className="glass-button"
              style={{
                padding: '10px 24px',
                fontSize: '13px'
              }}
            >
              {loading ? '◌ Running...' : '◆ Run Query'}
            </button>
            <span style={{ fontSize: '12px', color: 'var(--slate-500)', fontFamily: "'JetBrains Mono', monospace" }}>
              Ctrl+Enter
            </span>
          </div>
        </div>

        {error && (
          <div className="glass-card" style={{
            padding: '14px',
            borderLeft: '3px solid var(--coral)'
          }}>
            <div style={{ color: 'var(--coral)', fontSize: '13px', fontFamily: "'JetBrains Mono', monospace" }}>
              {error}
            </div>
          </div>
        )}

        {result && (
          <div className="glass-card" style={{
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden'
          }}>
            <div style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              padding: '12px 18px',
              borderBottom: '1px solid var(--glass-border)',
              fontSize: '13px',
              color: 'var(--slate-400)',
              fontFamily: "'DM Sans', sans-serif"
            }}>
              <span>
                <span style={{ color: 'var(--cyan)' }}>{result.row_count}</span> rows · <span style={{ fontFamily: "'JetBrains Mono', monospace" }}>{result.exec_time_ms}ms</span>
              </span>
              <button
                onClick={exportCsv}
                style={{
                  padding: '6px 14px',
                  borderRadius: '6px',
                  border: '1px solid var(--glass-border)',
                  background: 'transparent',
                  color: 'var(--slate-400)',
                  fontSize: '12px',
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

            <div style={{ flex: 1, overflow: 'auto' }}>
              <table className="glass-table">
                <thead>
                  <tr>
                    {result.columns.map(col => (
                      <th key={col} style={{
                        padding: '10px 14px',
                        textAlign: 'left',
                        color: 'var(--slate-400)',
                        fontWeight: 500,
                        position: 'sticky',
                        top: 0,
                        background: 'rgba(10, 14, 23, 0.9)'
                      }}>
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.rows.map((row, i) => (
                    <tr key={i}>
                      {result.columns.map(col => (
                        <td key={col} style={{ 
                          padding: '10px 14px', 
                          color: 'var(--slate-300)',
                          fontFamily: "'JetBrains Mono', monospace",
                          fontSize: '12px'
                        }}>
                          {row[col] === null ? <span style={{ color: 'var(--slate-500)' }}>NULL</span> : String(row[col])}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {queryHistory.length > 0 && !result && !error && (
          <div className="glass-card" style={{ padding: '14px' }}>
            <div style={{ fontSize: '12px', color: 'var(--slate-500)', marginBottom: '10px', fontFamily: "'DM Sans', sans-serif" }}>
              Recent Queries
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              {queryHistory.map((sql, i) => (
                <div
                  key={i}
                  onClick={() => setQuery(sql)}
                  style={{
                    padding: '8px 12px',
                    borderRadius: '6px',
                    fontSize: '12px',
                    color: 'var(--slate-400)',
                    cursor: 'pointer',
                    fontFamily: "'JetBrains Mono', monospace",
                    whiteSpace: 'nowrap',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    maxWidth: '100%',
                    transition: 'all 0.2s ease'
                  }}
                  onMouseEnter={(e) => {
                    e.target.style.background = 'rgba(34, 211, 238, 0.1)'
                    e.target.style.color = 'var(--cyan)'
                  }}
                  onMouseLeave={(e) => {
                    e.target.style.background = 'transparent'
                    e.target.style.color = 'var(--slate-400)'
                  }}
                >
                  {sql}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}