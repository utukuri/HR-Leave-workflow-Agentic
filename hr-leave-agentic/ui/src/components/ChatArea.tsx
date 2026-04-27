import { useState, useRef, useEffect } from 'react'
import type { ChatMessage } from '../store'

interface ChatAreaProps {
  messages: ChatMessage[]
  isStreaming: boolean
  onSend: (message: string) => void
  inputRef: React.RefObject<HTMLTextAreaElement | null>
}

const SUGGESTIONS = [
  'Apply casual leave for 3 days',
  'Check my leave balance',
  'Apply sick leave for today',
  'What is the casual leave policy?',
]

function AgentMessage({ msg }: { msg: ChatMessage }) {
  // Parse markdown-style bold
  const renderText = (text: string) => {
    return text.split('\n').map((line, i) => {
      const parts = line.split(/(\*\*[^*]+\*\*)/)
      return (
        <p key={i}>
          {parts.map((p, j) =>
            p.startsWith('**') && p.endsWith('**')
              ? <strong key={j}>{p.slice(2, -2)}</strong>
              : <span key={j}>{p}</span>
          )}
        </p>
      )
    })
  }

  return (
    <div className="agent-response">
      <div className="agent-response-header">
        <div className="agent-avatar">🤖</div>
        <div>
          <div className="agent-name">HR Leave Assistant</div>
          <div className="agent-model">AWS Bedrock · Claude Sonnet · AgentCore</div>
        </div>
      </div>
      <div className="agent-response-body">
        {msg.content ? renderText(msg.content) : (
          <div className="loading-dots">
            <div className="loading-dot" />
            <div className="loading-dot" />
            <div className="loading-dot" />
          </div>
        )}
      </div>
      {msg.citations && msg.citations.length > 0 && (
        <div className="citations">
          <div className="citations-title">📚 Policy References</div>
          {msg.citations.map((c, i) => (
            <span key={i} className="citation-chip">📄 {c}</span>
          ))}
        </div>
      )}
    </div>
  )
}

export function ChatArea({ messages, isStreaming, onSend, inputRef }: ChatAreaProps) {
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = () => {
    const text = input.trim()
    if (!text || isStreaming) return
    onSend(text)
    setInput('')
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  // Auto-resize textarea
  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
  }

  return (
    <div className="chat-area">
      <div className="chat-header">
        <h1 className="chat-title">Leave Assistant</h1>
        <p className="chat-subtitle">
          Ask me to apply leave, check balances, or explain HR policies
        </p>
      </div>

      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="welcome-screen">
            <div className="welcome-icon">🏖️</div>
            <h2 className="welcome-title">Hi there! I'm your HR Leave Assistant</h2>
            <p className="welcome-text">
              I'm powered by AWS Bedrock AgentCore. I can check HR policies, verify your
              leave balance, and apply leave — all in one conversation.
            </p>
            <div className="welcome-suggestions">
              {SUGGESTIONS.map(s => (
                <button
                  key={s}
                  className="suggestion-chip"
                  onClick={() => { onSend(s) }}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map(msg => (
            <div key={msg.id}>
              {msg.role === 'user' ? (
                <div className="message-user">
                  <div className="message-user-bubble">{msg.content}</div>
                </div>
              ) : (
                <AgentMessage msg={msg} />
              )}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      <div className="chat-input-area">
        <div className="chat-input-wrapper">
          <textarea
            ref={inputRef as React.RefObject<HTMLTextAreaElement>}
            id="chat-input"
            className="chat-input"
            rows={1}
            value={input}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            placeholder="Ask me anything about leave… e.g. 'Apply casual leave for 3 days'"
            disabled={isStreaming}
          />
          <button
            id="send-btn"
            className="send-btn"
            onClick={handleSend}
            disabled={!input.trim() || isStreaming}
            aria-label="Send message"
          >
            {isStreaming ? '⏳' : '➤'}
          </button>
        </div>
        <div className="input-hint">
          Press Enter to send · Shift+Enter for new line · Powered by AWS Bedrock AgentCore
        </div>
      </div>
    </div>
  )
}
