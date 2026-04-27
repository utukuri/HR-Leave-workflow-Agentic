import { useRef } from 'react'
import { useStore, type AgentStep, type ChatMessage } from './store'
import { LoginPage } from './components/LoginPage'
import { Sidebar } from './components/Sidebar'
import { ChatArea } from './components/ChatArea'
import { StepsPanel } from './components/StepsPanel'
import { streamChat } from './api'

function generateId() {
  return Math.random().toString(36).slice(2, 10)
}

export default function App() {
  const {
    token, employee, logout,
    messages, agentSteps, isStreaming,
    addMessage, addStep, clearSteps, setStreaming, appendAgentResponse,
  } = useStore()

  const inputRef = useRef<HTMLTextAreaElement>(null)
  const abortRef = useRef<(() => void) | null>(null)

  function handleSend(text: string) {
    if (!token || isStreaming) return

    // Add user message
    const userMsg: ChatMessage = {
      id: generateId(), role: 'user', content: text, timestamp: new Date(),
    }
    addMessage(userMsg)

    // Placeholder agent message
    const agentId = generateId()
    const agentMsg: ChatMessage = {
      id: agentId, role: 'agent', content: '', timestamp: new Date(),
    }
    addMessage(agentMsg)

    clearSteps()
    setStreaming(true)

    let finalContent = ''
    let finalCitations: string[] = []

    const abort = streamChat(
      token,
      text,
      (step) => {
        const s = step as AgentStep
        addStep(s)
        if (s.type === 'final_answer') {
          finalContent  = s.content || ''
          finalCitations = s.citations || []
        }
      },
      () => {
        appendAgentResponse(agentId, finalContent, finalCitations)
        setStreaming(false)
      },
      (err) => {
        appendAgentResponse(agentId, `❌ Error: ${err}`, [])
        setStreaming(false)
      }
    )
    abortRef.current = abort
  }

  if (!token) {
    return (
      <>
        <div className="app-bg" />
        <div className="app-shell">
          <LoginPage />
        </div>
      </>
    )
  }

  return (
    <>
      <div className="app-bg" />
      <div className="app-shell">
        {/* Topbar */}
        <header className="topbar">
          <div className="topbar-logo">
            <div className="topbar-logo-icon">🏢</div>
            <span>GlobalCorp</span>
            <span>HR Portal</span>
            <span className="topbar-badge">Powered by AWS Bedrock</span>
          </div>
          <div className="topbar-right">
            <div className="user-info">
              <div className="user-info-name">{employee?.name}</div>
              <div className="user-info-id">{employee?.id} · {employee?.department}</div>
            </div>
            <div
              className="avatar"
              onClick={logout}
              title="Click to logout"
              role="button"
              tabIndex={0}
              onKeyDown={e => e.key === 'Enter' && logout()}
            >
              {employee?.name.split(' ').map(n => n[0]).join('').slice(0, 2)}
            </div>
          </div>
        </header>

        {/* Main layout */}
        <main className="portal-layout">
          <Sidebar onQuickAction={handleSend} />
          <ChatArea
            messages={messages}
            isStreaming={isStreaming}
            onSend={handleSend}
            inputRef={inputRef}
          />
          <StepsPanel steps={agentSteps} isStreaming={isStreaming} />
        </main>
      </div>
    </>
  )
}
