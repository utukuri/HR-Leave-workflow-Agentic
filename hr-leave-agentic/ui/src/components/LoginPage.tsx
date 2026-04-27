import { useState } from 'react'
import { useStore } from '../store'
import { apiLogin, apiGetMe } from '../api'

export function LoginPage() {
  const { login, setBalances } = useStore()
  const [employeeId, setEmployeeId] = useState('E001')
  const [password, setPassword]     = useState('password123')
  const [loading, setLoading]       = useState(false)
  const [error, setError]           = useState('')

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const data = await apiLogin(employeeId, password)
      login(data.access_token, data.employee)
      // Fetch balances
      const me = await apiGetMe(data.access_token)
      setBalances(me.balances || {})
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-header">
          <div className="login-logo">🏢</div>
          <h1 className="login-title">GlobalCorp HR Portal</h1>
          <p className="login-subtitle">AI-Powered Leave Management System</p>
        </div>

        <form onSubmit={handleLogin}>
          {error && <div className="error-msg">⚠️ {error}</div>}

          <div className="form-group">
            <label className="form-label" htmlFor="employeeId">Employee ID</label>
            <input
              id="employeeId"
              className="form-input"
              type="text"
              value={employeeId}
              onChange={e => setEmployeeId(e.target.value)}
              placeholder="e.g. E001"
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="password">Password</label>
            <input
              id="password"
              className="form-input"
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              placeholder="Enter your password"
              required
            />
          </div>

          <button
            id="login-btn"
            className="btn-primary"
            type="submit"
            disabled={loading}
          >
            {loading ? '🔄 Signing in...' : '🔐 Sign In with Cognito (Mock)'}
          </button>
        </form>

        <div className="demo-creds">
          <div className="demo-creds-title">🧪 Demo Credentials</div>
          {[
            ['E001 — Alice Johnson', 'Engineering'],
            ['E002 — Bob Smith',     'Marketing'],
            ['E003 — Carol Williams','Finance'],
          ].map(([name, dept]) => (
            <div key={name} className="demo-cred-row">
              <span className="demo-cred-val">{name.split(' — ')[0]}</span>
              <span>{name.split(' — ')[1]} ({dept})</span>
            </div>
          ))}
          <div className="demo-cred-row" style={{ marginTop: 6 }}>
            <span style={{ color: 'var(--color-text-muted)' }}>Password for all:</span>
            <span className="demo-cred-val">password123</span>
          </div>
        </div>

        <div style={{ marginTop: 20, textAlign: 'center' }}>
          <div className="arch-pills" style={{ justifyContent: 'center' }}>
            <span className="arch-pill arch-pill-blue">AWS Bedrock</span>
            <span className="arch-pill arch-pill-purple">AgentCore</span>
            <span className="arch-pill arch-pill-green">OpenSearch</span>
            <span className="arch-pill arch-pill-orange">MCP Tools</span>
          </div>
        </div>
      </div>
    </div>
  )
}
