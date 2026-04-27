# HR Leave Management — Agentic RAG System

> **Use-case**: Employee types *"Apply casual leave for 3 days"* → AI agent retrieves HR policies from a vector store, checks leave balance via microservice, deducts leave if eligible, and responds with citations.

## Architecture

```
React UI (Employee Portal)
    │ POST /api/v1/chat (JWT)
    ▼
BFF — FastAPI (intent classify, SSE stream)
    │
    ▼
Bedrock Agent — ReAct Loop (Claude / AgentCore)
    │ tool calls via MCP
    ▼
MCP Server ──► Policy RAG (ChromaDB / OpenSearch)
            ──► Leave Balance  ┐
            ──► Leave Apply    ├─► Leave Microservice (FastAPI / SQLite)
            ──► Calendar Check ┘
                               ──► Kafka event ──► Notification Service
```

## Tech Stack

| Layer | Local Mock | Production |
|---|---|---|
| UI | React 18 + Vite | React MFE (Module Federation) |
| BFF | Python FastAPI | Java Spring Boot on EKS |
| Agent | Python ReAct + Claude | AWS Bedrock AgentCore |
| Vector Store | ChromaDB | Amazon OpenSearch |
| Microservices | Python FastAPI + SQLite | Java Spring Boot + PostgreSQL |
| Events | asyncio Queue | Apache Kafka (MSK) |
| Auth | Mock JWT | Amazon Cognito |
| Cache | In-memory dict | ElastiCache Redis |

## Quick Start

### Prerequisites
```bash
python 3.11+
node 18+
pip install -r requirements.txt  # per service
```

### 1. Set environment variables
```bash
cp .env.example .env
# Edit .env and set your ANTHROPIC_API_KEY (or leave as MOCK for deterministic mode)
```

### 2. Ingest HR policies into vector store
```bash
cd knowledge-base
pip install -r requirements.txt
python ingest.py
```

### 3. Start backend services (4 terminals)
```bash
# Terminal 1 – Leave Microservice
cd microservices/leave-service && uvicorn main:app --port 8001 --reload

# Terminal 2 – Notification Service
cd microservices/notification-service && uvicorn main:app --port 8002 --reload

# Terminal 3 – MCP Server
cd mcp-server && uvicorn main:app --port 8003 --reload

# Terminal 4 – BFF
cd bff && uvicorn main:app --port 8000 --reload
```

### 4. Start UI
```bash
cd ui && npm install && npm run dev
# Opens http://localhost:5173
```

### 5. Login & Test
- **Employee ID**: `E001` | **Password**: `password123`
- Type: `apply casual leave for 3 days`
- Watch the real-time agentic steps unfold!

## Flow Walkthrough

1. **Employee types query** → BFF classifies intent as `APPLY_LEAVE`
2. **Bedrock Agent starts ReAct loop**
   - *Thought*: Need policy + balance before applying
3. **Tool: `get_leave_policies`** → MCP → ChromaDB semantic search → top-5 policy chunks
4. **Tool: `check_leave_balance`** → MCP → Leave Service → SQLite → balance=8 days
5. **Tool: `check_calendar`** → MCP → no conflicts
6. **Tool: `apply_leave`** → MCP → Leave Service → deducts 3 days → Kafka event
7. **Kafka** → Notification Service logs mock email
8. **Agent synthesizes response** with policy citations
9. **SSE stream** delivers each step to React UI in real time

## Project Structure

```
hr-leave-agentic/
├── ui/                    # React 18 + Vite + TypeScript
├── bff/                   # Python FastAPI BFF
├── agent/                 # Bedrock Agent ReAct mock
├── mcp-server/            # MCP tool gateway
├── microservices/
│   ├── leave-service/     # Leave CRUD + balance
│   └── notification-service/
├── knowledge-base/        # Policy docs + ingest pipeline
└── infra/                 # Config references (IaC)
```
