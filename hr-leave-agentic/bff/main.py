"""
BFF — Backend For Frontend
===========================
Mocks: Java Spring Boot BFF on EKS with Istio mTLS
Port : 8000

Endpoints:
  POST /api/v1/auth/login     → mock Cognito JWT issuance
  POST /api/v1/chat           → SSE stream (intent classify → agent → stream steps)
  GET  /api/v1/me             → get current employee profile
  GET  /health
"""

import os
import json
import logging
import asyncio
from datetime import datetime, timedelta
from typing import AsyncIterator

from dotenv import load_dotenv
from pathlib import Path

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
from jose import jwt, JWTError
import httpx

# Import agent runner
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "agent"))
from bedrock_agent import run_agent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

JWT_SECRET    = os.getenv("JWT_SECRET", "hr-leave-agentic-secret-key-2024")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
LEAVE_SVC_URL = os.getenv("LEAVE_SERVICE_URL", "http://localhost:8001")
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

app = FastAPI(
    title="HR Leave BFF",
    description="Backend-For-Frontend: intent classification, auth, SSE streaming",
    version="1.0.0",
    docs_url="/swagger-ui",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)

# ── In-memory session store (mocks Redis) ─────────────────────────────────────
sessions: dict[str, dict] = {}


# ── Models ────────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    employeeId: str
    password:   str

class ChatRequest(BaseModel):
    message:    str
    sessionId:  Optional[str] = None


# ── Auth helpers ──────────────────────────────────────────────────────────────
MOCK_USERS = {
    "E001": {"name": "Alice Johnson",  "email": "alice.johnson@globalcorp.com",  "department": "Engineering", "password": "password123"},
    "E002": {"name": "Bob Smith",      "email": "bob.smith@globalcorp.com",      "department": "Marketing",   "password": "password123"},
    "E003": {"name": "Carol Williams", "email": "carol.w@globalcorp.com",        "department": "Finance",     "password": "password123"},
    "M001": {"name": "David Manager",  "email": "david.m@globalcorp.com",        "department": "Engineering", "password": "password123"},
}

def create_token(employee_id: str, name: str) -> str:
    payload = {
        "sub":  employee_id,
        "name": name,
        "iat":  datetime.utcnow(),
        "exp":  datetime.utcnow() + timedelta(hours=8),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_token(authorization: str = Header(...)) -> dict:
    try:
        token   = authorization.replace("Bearer ", "")
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError as e:
        raise HTTPException(401, f"Invalid token: {e}")


# ── Intent Classifier ─────────────────────────────────────────────────────────
INTENT_PATTERNS = {
    "APPLY_LEAVE":    ["apply", "take", "request", "book", "casual leave", "sick leave", "annual leave", "cl", "sl", "el"],
    "CHECK_BALANCE":  ["balance", "how many", "remaining", "left", "available leave"],
    "CANCEL_LEAVE":   ["cancel", "withdraw", "revoke"],
    "LEAVE_STATUS":   ["status", "approved", "pending", "application"],
    "POLICY_QUERY":   ["policy", "rules", "eligible", "entitlement", "allowed"],
}

def classify_intent(message: str) -> str:
    msg_lower = message.lower()
    for intent, keywords in INTENT_PATTERNS.items():
        if any(kw in msg_lower for kw in keywords):
            return intent
    return "GENERAL"


# ── SSE Event Generator ───────────────────────────────────────────────────────
async def generate_sse_stream(employee_id: str, message: str) -> AsyncIterator[str]:
    """Run the ReAct agent and yield each step as SSE event."""

    step_buffer: list[dict] = []

    def emit_step(step_data: dict):
        step_buffer.append(step_data)

    async def yield_buffered():
        while True:
            if step_buffer:
                step = step_buffer.pop(0)
                yield f"data: {json.dumps(step)}\n\n"
            await asyncio.sleep(0.05)

    # Start agent coroutine
    agent_task = asyncio.create_task(run_agent(employee_id, message, emit_step))

    # Stream events while agent runs
    while not agent_task.done():
        while step_buffer:
            step = step_buffer.pop(0)
            yield f"data: {json.dumps(step)}\n\n"
        await asyncio.sleep(0.1)

    # Drain remaining events
    while step_buffer:
        step = step_buffer.pop(0)
        yield f"data: {json.dumps(step)}\n\n"

    # Handle agent exceptions
    if agent_task.exception():
        err = str(agent_task.exception())
        logger.error(f"Agent error: {err}")
        yield f"data: {json.dumps({'type': 'error', 'content': err})}\n\n"

    yield "data: [DONE]\n\n"


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "UP", "service": "bff", "timestamp": datetime.utcnow().isoformat()}


@app.post("/api/v1/auth/login")
def login(req: LoginRequest):
    """Mock Cognito OIDC login → returns JWT."""
    user = MOCK_USERS.get(req.employeeId)
    if not user or user["password"] != req.password:
        raise HTTPException(401, "Invalid credentials")

    token = create_token(req.employeeId, user["name"])
    logger.info(f"✅  Login: {req.employeeId} ({user['name']})")

    return {
        "access_token": token,
        "token_type":   "bearer",
        "expires_in":   28800,
        "employee": {
            "id":         req.employeeId,
            "name":       user["name"],
            "email":      user["email"],
            "department": user["department"],
        },
    }


@app.get("/api/v1/me")
async def get_me(claims: dict = Depends(verify_token)):
    """Return current employee profile + leave balances."""
    emp_id = claims["sub"]
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # Get profile
            emp_resp = await client.get(f"{LEAVE_SVC_URL}/employees/{emp_id}")
            emp_data = emp_resp.json() if emp_resp.status_code == 200 else {}

            # Get balances for all types
            balances = {}
            for lt in ["CL", "SL", "EL"]:
                bal_resp = await client.get(
                    f"{LEAVE_SVC_URL}/leave/balance",
                    params={"employeeId": emp_id, "leaveType": lt, "year": 2025},
                )
                if bal_resp.status_code == 200:
                    b = bal_resp.json()
                    balances[lt] = {
                        "total":     b.get("total_days", 0),
                        "used":      b.get("used_days", 0),
                        "available": b.get("available_days", 0),
                        "label":     b.get("type_name", lt),
                    }
    except Exception as e:
        logger.warning(f"Leave service unavailable: {e}")
        emp_data = {"employee_id": emp_id, "name": claims.get("name", emp_id)}
        balances = {
            "CL": {"total": 12, "used": 4, "available": 8,  "label": "Casual Leave"},
            "SL": {"total": 12, "used": 2, "available": 10, "label": "Sick Leave"},
            "EL": {"total": 18, "used": 5, "available": 13, "label": "Earned Leave"},
        }

    return {"employee": emp_data, "balances": balances}


@app.post("/api/v1/chat")
async def chat(req: ChatRequest, claims: dict = Depends(verify_token)):
    """
    Main chat endpoint — intent classify → Bedrock Agent → SSE stream.
    Returns Server-Sent Events with real-time agent steps.
    """
    employee_id = claims["sub"]
    intent      = classify_intent(req.message)

    logger.info(f"💬  Chat: emp={employee_id} intent={intent} msg='{req.message[:60]}'")

    # Emit initial metadata event
    async def stream_with_header():
        # Header event
        header = {
            "type":       "header",
            "intent":     intent,
            "employeeId": employee_id,
            "message":    req.message,
            "timestamp":  datetime.utcnow().isoformat(),
        }
        yield f"data: {json.dumps(header)}\n\n"

        async for chunk in generate_sse_stream(employee_id, req.message):
            yield chunk

    return StreamingResponse(
        stream_with_header(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":    "no-cache",
            "X-Accel-Buffering": "no",
            "Connection":       "keep-alive",
        },
    )
