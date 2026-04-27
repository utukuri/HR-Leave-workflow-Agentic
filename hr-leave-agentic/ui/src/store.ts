// Zustand store for application state
import { create } from 'zustand'

export interface Employee {
  id: string
  name: string
  email: string
  department: string
}

export interface Balance {
  total: number
  used: number
  available: number
  label: string
}

export interface AgentStep {
  step: number
  type: 'thought' | 'action' | 'observation' | 'final_answer' | 'error' | 'header'
  content?: string
  tool?: string
  input?: Record<string, unknown>
  result?: unknown
  citations?: string[]
  intent?: string
  employeeId?: string
  message?: string
  timestamp?: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'agent'
  content: string
  citations?: string[]
  timestamp: Date
  steps?: AgentStep[]
}

interface AppState {
  // Auth
  token: string | null
  employee: Employee | null
  balances: Record<string, Balance>
  login: (token: string, employee: Employee) => void
  logout: () => void
  setBalances: (b: Record<string, Balance>) => void

  // Chat
  messages: ChatMessage[]
  agentSteps: AgentStep[]
  isStreaming: boolean
  addMessage: (msg: ChatMessage) => void
  addStep: (step: AgentStep) => void
  clearSteps: () => void
  setStreaming: (v: boolean) => void
  appendAgentResponse: (id: string, content: string, citations: string[]) => void
}

export const useStore = create<AppState>((set) => ({
  token: null,
  employee: null,
  balances: {},
  login: (token, employee) => set({ token, employee }),
  logout: () => set({ token: null, employee: null, balances: {}, messages: [], agentSteps: [] }),
  setBalances: (balances) => set({ balances }),

  messages: [],
  agentSteps: [],
  isStreaming: false,
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  addStep: (step) => set((s) => ({ agentSteps: [...s.agentSteps, step] })),
  clearSteps: () => set({ agentSteps: [] }),
  setStreaming: (v) => set({ isStreaming: v }),
  appendAgentResponse: (id, content, citations) =>
    set((s) => ({
      messages: s.messages.map((m) =>
        m.id === id ? { ...m, content, citations, steps: s.agentSteps } : m
      ),
    })),
}))
