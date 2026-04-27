import type { AgentStep } from '../store'

const STEP_CONFIG = {
  thought:     { label: '🧠 Thought',      cls: 'step-thought' },
  action:      { label: '⚡ Action',        cls: 'step-action' },
  observation: { label: '👁️ Observation',  cls: 'step-observation' },
  final_answer:{ label: '✅ Final Answer',  cls: 'step-final' },
  error:       { label: '❌ Error',         cls: 'step-error' },
  header:      { label: '📨 Request',       cls: 'step-action' },
}

interface StepsPanelProps {
  steps: AgentStep[]
  isStreaming: boolean
}

function truncateJson(obj: unknown, maxLen = 200): string {
  const s = JSON.stringify(obj, null, 1)
  return s.length > maxLen ? s.slice(0, maxLen) + '…' : s
}

export function StepsPanel({ steps, isStreaming }: StepsPanelProps) {
  const visibleSteps = steps.filter(s => s.type !== 'header')

  return (
    <div className="steps-panel">
      <div className="steps-header">
        <div className="steps-header-title">
          <span>🤖</span>
          <span>Agent ReAct Trace</span>
          {isStreaming && (
            <div className="loading-dots" style={{ marginLeft: 4 }}>
              <div className="loading-dot" />
              <div className="loading-dot" />
              <div className="loading-dot" />
            </div>
          )}
        </div>
        <div style={{ fontSize: 10, color: 'var(--color-text-muted)', marginTop: 4 }}>
          AWS Bedrock AgentCore · Claude Sonnet
        </div>
      </div>

      <div className="steps-body">
        {visibleSteps.length === 0 && !isStreaming && (
          <div style={{ color: 'var(--color-text-muted)', fontSize: 12, textAlign: 'center', padding: '24px 8px' }}>
            <div style={{ fontSize: 24, marginBottom: 8 }}>🤖</div>
            Agent steps will appear here in real time as the ReAct loop executes.
          </div>
        )}

        {visibleSteps.map((step, i) => {
          const config = STEP_CONFIG[step.type] || STEP_CONFIG.thought
          const isLast = i === visibleSteps.length - 1 && isStreaming

          return (
            <div
              key={`${step.step}-${i}`}
              className={`step-card ${config.cls} ${isLast ? 'step-active' : ''}`}
            >
              <div className="step-label">
                <span>{config.label}</span>
                {step.tool && (
                  <span className="step-tool-badge">{step.tool}</span>
                )}
                <span style={{ marginLeft: 'auto', color: 'var(--color-text-muted)', fontSize: 9 }}>
                  #{step.step}
                </span>
              </div>

              {step.content && (
                <div className="step-content">{step.content}</div>
              )}

              {step.input && Object.keys(step.input).length > 0 && (
                <div className="step-json">
                  <div style={{ color: 'var(--color-accent)', marginBottom: 2, fontSize: 9 }}>INPUT:</div>
                  {truncateJson(step.input)}
                </div>
              )}

              {step.result && (
                <div className="step-json">
                  <div style={{ color: 'var(--color-success)', marginBottom: 2, fontSize: 9 }}>RESULT:</div>
                  {truncateJson(step.result)}
                </div>
              )}
            </div>
          )
        })}

        {isStreaming && visibleSteps.length > 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px', fontSize: 11, color: 'var(--color-text-muted)' }}>
            <div className="loading-dots">
              <div className="loading-dot" />
              <div className="loading-dot" />
              <div className="loading-dot" />
            </div>
            Processing…
          </div>
        )}
      </div>
    </div>
  )
}
