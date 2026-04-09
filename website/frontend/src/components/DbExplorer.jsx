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
    <div style={{ display: 'grid', gridTemplateColumns: '250px 1fr', gap: '16px', height: 'calc(100vh - 120px)' }}>
      <div style={{
        background: 'var(--bg-card)',
        borderRadius: '8px',
        border: '1px solid var(--border)',
        padding: '12px',
        overflowY: 'auto'
      }}>
        <div style={{ fontSize: '14px', fontWeight: 600, marginBottom: '12px' }}>Schema</div>
        {tables.length === 0 ? (
          <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>Loading...</div>
        ) : (
          tables.map(table => (
            <div key={table.name} style={{ marginBottom: '8px' }}>
              <div
                onClick={() => setExpandedTable(expandedTable === table.name ? null : table.name)}
                style={{
                  padding: '6px 8px',
                  borderRadius: '4px',
                  cursor: 'pointer',
                  fontSize: '13px',
                  fontWeight: 500,
                  background: expandedTable === table.name ? 'rgba(88, 166, 255, 0.1)' : 'transparent'
                }}
              >
                {table.name}
              </div>
              {expandedTable === table.name && (
                <div style={{ paddingLeft: '16px' }}>
                  {table.columns.map(col => (
                    <div
                      key={col.name}
                      onClick={() => insertAtCursor(col.name)}
                      style={{
                        padding: '4px 8px',
                        fontSize: '12px',
                        color: 'var(--text-secondary)',
                        cursor: 'pointer',
                        borderRadius: '4px'
                      }}
                    >
                      {col.name} <span style={{ color: 'var(--border)' }}>({col.type})</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <div style={{
          background: 'var(--bg-card)',
          borderRadius: '8px',
          border: '1px solid var(--border)',
          padding: '12px'
        }}>
          <div style={{
            padding: '6px 12px',
            borderRadius: '4px',
            background: 'rgba(210, 153, 34, 0.15)',
            color: 'var(--yellow)',
            fontSize: '12px',
            fontWeight: 500,
            marginBottom: '12px',
            display: 'inline-block'
          }}>
            SELECT queries only — no mutations
          </div>

          <textarea
            ref={textareaRef}
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="SELECT * FROM ..."
            style={{
              width: '100%',
              minHeight: '120px',
              padding: '12px',
              borderRadius: '6px',
              border: '1px solid var(--border)',
              background: 'var(--bg-primary)',
              color: 'var(--text-primary)',
              fontFamily: 'monospace',
              fontSize: '13px',
              resize: 'vertical'
            }}
          />

          <div style={{ display: 'flex', gap: '8px', marginTop: '12px', flexWrap: 'wrap' }}>
            {quickQueries.map(q => (
              <button
                key={q.label}
                onClick={() => { setQuery(q.sql); runQuery(q.sql) }}
                style={{
                  padding: '4px 10px',
                  borderRadius: '4px',
                  border: '1px solid var(--border)',
                  background: 'transparent',
                  color: 'var(--text-secondary)',
                  fontSize: '12px',
                  cursor: 'pointer'
                }}
              >
                {q.label}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '12px', marginTop: '12px', alignItems: 'center' }}>
            <button
              onClick={() => runQuery()}
              disabled={loading || !query.trim()}
              style={{
                padding: '8px 20px',
                borderRadius: '6px',
                border: 'none',
                background: query.trim() ? 'var(--blue)' : 'var(--border)',
                color: 'var(--bg-primary)',
                fontWeight: 500,
                fontSize: '13px',
                cursor: query.trim() ? 'pointer' : 'not-allowed',
                opacity: loading ? 0.7 : 1
              }}
            >
              {loading ? 'Running...' : 'Run Query (Ctrl+Enter)'}
            </button>
          </div>
        </div>

        {error && (
          <div style={{
            padding: '12px',
            borderRadius: '6px',
            background: 'rgba(248, 81, 73, 0.15)',
            color: 'var(--red)',
            fontSize: '13px'
          }}>
            {error}
          </div>
        )}

        {result && (
          <div style={{
            background: 'var(--bg-card)',
            borderRadius: '8px',
            border: '1px solid var(--border)',
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden'
          }}>
            <div style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              padding: '10px 16px',
              borderBottom: '1px solid var(--border)',
              fontSize: '13px',
              color: 'var(--text-secondary)'
            }}>
              <span>{result.row_count} rows · {result.exec_time_ms} ms</span>
              <button
                onClick={exportCsv}
                style={{
                  padding: '4px 10px',
                  borderRadius: '4px',
                  border: '1px solid var(--border)',
                  background: 'transparent',
                  color: 'var(--text-secondary)',
                  fontSize: '12px',
                  cursor: 'pointer'
                }}
              >
                Export CSV
              </button>
            </div>

            <div style={{ flex: 1, overflow: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '12px' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {result.columns.map(col => (
                      <th key={col} style={{
                        padding: '8px 12px',
                        textAlign: 'left',
                        color: 'var(--text-secondary)',
                        fontWeight: 500,
                        position: 'sticky',
                        top: 0,
                        background: 'var(--bg-card)'
                      }}>
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.rows.map((row, i) => (
                    <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                      {result.columns.map(col => (
                        <td key={col} style={{ padding: '8px 12px', color: 'var(--text-primary)' }}>
                          {row[col] === null ? <span style={{ color: 'var(--text-secondary)' }}>NULL</span> : String(row[col])}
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
          <div style={{
            background: 'var(--bg-card)',
            borderRadius: '8px',
            border: '1px solid var(--border)',
            padding: '12px'
          }}>
            <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '8px' }}>Recent Queries</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              {queryHistory.map((sql, i) => (
                <div
                  key={i}
                  onClick={() => setQuery(sql)}
                  style={{
                    padding: '6px 8px',
                    borderRadius: '4px',
                    fontSize: '12px',
                    color: 'var(--text-secondary)',
                    cursor: 'pointer',
                    fontFamily: 'monospace',
                    whiteSpace: 'nowrap',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    maxWidth: '100%'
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