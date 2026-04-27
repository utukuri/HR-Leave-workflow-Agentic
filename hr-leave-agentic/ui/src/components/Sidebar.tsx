import { useStore } from '../store'

const QUICK_ACTIONS = [
  { icon: '🏖️', label: 'Apply casual leave for 3 days' },
  { icon: '🤒', label: 'Apply sick leave for today' },
  { icon: '📅', label: 'Check my leave balance' },
  { icon: '📋', label: 'What is the casual leave policy?' },
  { icon: '❌', label: 'Cancel my last leave application' },
]

interface SidebarProps {
  onQuickAction: (text: string) => void
}

export function Sidebar({ onQuickAction }: SidebarProps) {
  const { employee, balances } = useStore()

  const balanceItems = [
    { key: 'CL', cls: 'balance-cl', icon: '🏖️' },
    { key: 'SL', cls: 'balance-sl', icon: '🤒' },
    { key: 'EL', cls: 'balance-el', icon: '📅' },
  ]

  return (
    <aside className="sidebar">
      {/* Employee card */}
      <div className="balance-card" style={{ background: 'rgba(79,156,249,0.05)', borderColor: 'rgba(79,156,249,0.15)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <div className="avatar" style={{ width: 40, height: 40, fontSize: 15, flexShrink: 0 }}>
            {employee?.name.split(' ').map(n => n[0]).join('').slice(0, 2)}
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: 14 }}>{employee?.name}</div>
            <div style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>{employee?.id} · {employee?.department}</div>
          </div>
        </div>
      </div>

      {/* Leave Balances */}
      <div>
        <div className="sidebar-section-title">Leave Balance — 2025</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {balanceItems.map(({ key, cls, icon }) => {
            const b = balances[key]
            const pct = b ? Math.round((b.available / b.total) * 100) : 0
            return (
              <div key={key} className={`balance-card ${cls}`}>
                <div className="balance-label">{icon} {b?.label || key}</div>
                <div className="balance-row">
                  <span className="balance-count">{b?.available ?? '—'}</span>
                  <span className="balance-total">/ {b?.total ?? 0} days</span>
                </div>
                <div className="balance-bar">
                  <div className="balance-bar-fill" style={{ width: `${pct}%` }} />
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Quick Actions */}
      <div>
        <div className="sidebar-section-title">Quick Actions</div>
        <div className="quick-actions">
          {QUICK_ACTIONS.map(a => (
            <button
              key={a.label}
              className="quick-action-btn"
              onClick={() => onQuickAction(a.label)}
            >
              <span className="quick-action-icon">{a.icon}</span>
              <span>{a.label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Architecture info */}
      <div>
        <div className="sidebar-section-title">Powered By</div>
        <div className="arch-pills">
          <span className="arch-pill arch-pill-blue">Bedrock AgentCore</span>
          <span className="arch-pill arch-pill-purple">ReAct Loop</span>
          <span className="arch-pill arch-pill-green">ChromaDB RAG</span>
          <span className="arch-pill arch-pill-orange">MCP Server</span>
          <span className="arch-pill arch-pill-blue">SSE Stream</span>
          <span className="arch-pill arch-pill-green">FastAPI BFF</span>
          <span className="arch-pill arch-pill-orange">Kafka Events</span>
        </div>
      </div>
    </aside>
  )
}
