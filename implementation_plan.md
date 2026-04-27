# HR Leave Management — Agentic RAG Full-Stack Project

## Overview

Build a **complete mock** of an AI-powered HR Leave Management system that handles the use-case: *"Apply casual leave for 3 days"* end-to-end.

The system follows your architecture diagrams faithfully:

```
React UI → API Gateway (mock) → BFF Spring Boot (mock Python FastAPI) →
AWS Bedrock Agent (ReAct/AgentCore) →
MCP Tool Layer → Java Microservices (mock FastAPI) →
PostgreSQL (mock) + OpenSearch (mock) + Kafka (mock events)
```

All AWS services are **mocked locally** so the project runs without cloud credentials, while the code is structured exactly as it would be in production.

---

## Project Structure

```
d:\Dev\My-AI-Project1\
└── hr-leave-agentic/
    ├── README.md
    ├── docker-compose.yml            ← spins up all services locally
    │
    ├── ui/                           ← React 18 + Vite + TypeScript
    │   ├── src/
    │   │   ├── components/
    │   │   │   ├── ChatBar.tsx       ← leave search/chat bar
    │   │   │   ├── ChatResponse.tsx  ← streaming SSE response
    │   │   │   ├── CitationPanel.tsx ← policy citations
    │   │   │   └── StatusTimeline.tsx ← live step tracker
    │   │   ├── App.tsx
    │   │   └── main.tsx
    │   └── package.json
    │
    ├── bff/                          ← Python FastAPI (BFF layer)
    │   ├── main.py                   ← /api/v1/chat endpoint (SSE)
    │   ├── auth.py                   ← mock JWT / Cognito
    │   ├── session.py                ← Redis session mock
    │   ├── intent_classifier.py      ← classifies APPLY_LEAVE intent
    │   └── requirements.txt
    │
    ├── agent/                        ← AWS Bedrock AgentCore (mock)
    │   ├── bedrock_agent.py          ← ReAct loop using boto3 / mock
    │   ├── tools/
    │   │   ├── policy_rag_tool.py    ← OpenSearch vector search
    │   │   ├── leave_balance_tool.py ← calls Leave microservice
    │   │   ├── leave_apply_tool.py   ← calls Leave microservice
    │   │   └── calendar_tool.py      ← conflict check
    │   ├── guardrails.py
    │   └── requirements.txt
    │
    ├── mcp-server/                   ← MCP server (FastAPI, gRPC-style)
    │   ├── main.py                   ← tool manifest + routing
    │   ├── policy_rag.py             ← RAG retrieval from OpenSearch mock
    │   ├── leave_balance.py          ← proxy to Leave microservice
    │   ├── leave_apply.py            ← proxy to Leave microservice
    │   └── requirements.txt
    │
    ├── microservices/
    │   ├── leave-service/            ← Java Spring Boot mock (Python FastAPI)
    │   │   ├── main.py               ← /balance, /apply, /cancel
    │   │   ├── db.py                 ← SQLite mock of PostgreSQL
    │   │   ├── kafka_producer.py     ← publishes LEAVE_APPLIED event
    │   │   └── requirements.txt
    │   │
    │   └── notification-service/     ← subscribes Kafka, sends email mock
    │       ├── main.py
    │       └── requirements.txt
    │
    ├── knowledge-base/               ← S3 + OpenSearch ingestion pipeline mock
    │   ├── ingest.py                 ← chunks, embeds, indexes policies
    │   ├── policies/
    │   │   ├── casual_leave_policy.txt
    │   │   ├── sick_leave_policy.txt
    │   │   └── annual_leave_policy.txt
    │   └── requirements.txt
    │
    └── infra/                        ← IaC reference (not deployed)
        ├── bedrock_agent_config.json
        ├── opensearch_index_mapping.json
        └── kafka_topics.json
```

---

## Layer-by-Layer Plan

### 1. UI (React + Vite + TypeScript)
- Modern dark glassmorphism design
- **Employee login screen** (mock Cognito)
- **Leave chat bar** — employee types "apply casual leave for 3 days"
- **Real-time SSE streaming** — shows each agent step as it executes
- **Status timeline** — shows: Policy Retrieved → Balance Checked → Leave Applied
- **Citation panel** — shows policy document excerpts with page references
- Zustand for state management

### 2. BFF — Python FastAPI
- `POST /api/v1/chat` — accepts message + JWT, returns SSE stream
- Mock JWT validation (HS256)
- Redis session (in-memory dict mock)
- Intent classifier using simple keyword match + Claude Haiku call option
- Streams agent steps back via SSE

### 3. Agent — AWS Bedrock AgentCore Mock
- ReAct loop: Thought → Action → Observation → repeat
- Uses `boto3` with `bedrock-agent-runtime` (or local LLM mock if no credentials)
- **Fallback**: pure Python ReAct with OpenAI-compatible Claude call
- Tools registered: `get_leave_policies`, `check_leave_balance`, `apply_leave`, `check_calendar`
- Guardrails: PII check, output validation

### 4. MCP Server — FastAPI
- OpenAPI manifest at `/.well-known/tools.json`
- Tool endpoints: `/tools/policy_rag`, `/tools/leave_balance`, `/tools/leave_apply`
- Each tool calls the appropriate microservice

### 5. Leave Microservice — Python FastAPI (mocks Java Spring Boot)
- `GET /leave/balance?employeeId=E001&leaveType=casual`
- `POST /leave/apply` — deducts balance, writes to SQLite
- `POST /leave/cancel`
- Publishes events to local Kafka (or in-memory event bus)

### 6. Knowledge Base — Ingestion Pipeline
- 3 HR policy documents (casual, sick, annual)
- `ingest.py` uses `sentence-transformers` to embed chunks
- Stores in a local ChromaDB (mocks OpenSearch vector index)
- RAG retrieval: top-5 chunks with cosine similarity

### 7. Notification Service
- Subscribes to Kafka topic `leave.applied`
- Prints/logs mock email notification

---

## Technology Choices (Mock-Friendly)

| Production | Local Mock |
|---|---|
| AWS Bedrock Agents | boto3 mock OR direct Anthropic API call |
| Amazon OpenSearch | ChromaDB (local vector store) |
| Amazon S3 | Local `policies/` folder |
| Amazon Cognito | Mock JWT (PyJWT) |
| Java Spring Boot | Python FastAPI (same REST API) |
| PostgreSQL (RDS) | SQLite |
| Apache Kafka (MSK) | In-process event bus (asyncio Queue) |
| Redis (ElastiCache) | In-memory dict |
| Amazon EKS | Docker Compose |

---

## Open Questions

> [!IMPORTANT]
> **Do you have an Anthropic or AWS Bedrock API key?**
> The agent needs an LLM. Options:
> - Use your Anthropic key (Claude) — recommended for local demo
> - Use AWS Bedrock credentials
> - Use a fully mocked deterministic agent (no API key needed)

> [!IMPORTANT]
> **Target directory**: I'll create this at `d:\Dev\My-AI-Project1\hr-leave-agentic\`. Is that OK?

> [!NOTE]
> The Java microservices will be mocked as Python FastAPI services with identical REST contracts. The code structure, Swagger docs, and DB schema will match what a real Java Spring Boot service would expose.

---

## Verification Plan

### Automated
1. Start all services via `docker-compose up` or individual `uvicorn` commands
2. Run `pytest` on BFF and microservices
3. Run `ingest.py` to populate knowledge base

### Manual / Browser
1. Open `http://localhost:5173` — login as employee
2. Type "apply casual leave for 3 days"
3. Watch SSE stream show each step in real time
4. Verify leave balance decremented in SQLite
5. Verify Kafka event published (logged)
6. Verify citation panel shows policy excerpts

### Files created: ~30+ files across 7 components
