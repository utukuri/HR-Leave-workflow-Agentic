"""
MCP Server — Tool Gateway
==========================
Mocks: MCP (Model Context Protocol) gRPC/REST gateway with per-domain tool routing
Port : 8003

Tools exposed:
  POST /tools/policy_rag       → ChromaDB semantic search
  POST /tools/leave_balance    → Leave Microservice GET /leave/balance
  POST /tools/leave_apply      → Leave Microservice POST /leave/apply
  POST /tools/calendar_check   → Mock calendar conflict check
  GET  /.well-known/tools.json → OpenAPI tool manifest for the agent
"""

import logging
from datetime import date, timedelta

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

from policy_rag import retrieve_policies

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

LEAVE_SERVICE_URL = "http://localhost:8001"

app = FastAPI(
    title="MCP Tool Gateway",
    description="Model Context Protocol server exposing HR tools to Bedrock Agent",
    version="1.0.0",
    docs_url="/swagger-ui",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request/Response models ───────────────────────────────────────────────────
class PolicyRagRequest(BaseModel):
    query:   str
    top_k:   int = 5


class LeaveBalanceRequest(BaseModel):
    employeeId: str
    leaveType:  str
    year:       int = 2025


class LeaveApplyRequest(BaseModel):
    employeeId: str
    leaveType:  str
    startDate:  str
    endDate:    str
    numDays:    float
    reason:     Optional[str] = None


class CalendarCheckRequest(BaseModel):
    employeeId: str
    startDate:  str
    endDate:    str


# ── Tool Manifest (MCP OpenAPI spec) ─────────────────────────────────────────
TOOL_MANIFEST = {
    "schema_version": "1.0",
    "name":           "hr-leave-tools",
    "description":    "HR Leave Management tools for the Bedrock Agent",
    "tools": [
        {
            "name":        "get_leave_policies",
            "description": "Retrieve relevant HR leave policy chunks from the vector store using semantic search. Use this to understand eligibility, entitlement, and rules before applying leave.",
            "endpoint":    "/tools/policy_rag",
            "method":      "POST",
            "parameters": {
                "query":  {"type": "string",  "description": "Natural language query about leave policy"},
                "top_k":  {"type": "integer", "description": "Number of policy chunks to return", "default": 5},
            },
        },
        {
            "name":        "check_leave_balance",
            "description": "Check the available leave balance for an employee. Returns total, used, pending, and available days.",
            "endpoint":    "/tools/leave_balance",
            "method":      "POST",
            "parameters": {
                "employeeId": {"type": "string",  "description": "Employee ID (e.g. E001)"},
                "leaveType":  {"type": "string",  "description": "Leave type code: CL (Casual), SL (Sick), EL (Earned)"},
                "year":       {"type": "integer", "description": "Calendar year", "default": 2025},
            },
        },
        {
            "name":        "apply_leave",
            "description": "Submit a leave application for an employee. Deducts from balance if eligible. Returns application ID and updated balance.",
            "endpoint":    "/tools/leave_apply",
            "method":      "POST",
            "parameters": {
                "employeeId": {"type": "string", "description": "Employee ID"},
                "leaveType":  {"type": "string", "description": "Leave type code"},
                "startDate":  {"type": "string", "description": "Start date YYYY-MM-DD"},
                "endDate":    {"type": "string", "description": "End date YYYY-MM-DD"},
                "numDays":    {"type": "number", "description": "Number of leave days"},
                "reason":     {"type": "string", "description": "Reason for leave"},
            },
        },
        {
            "name":        "check_calendar",
            "description": "Check for calendar conflicts, blackout periods, team availability, and public holidays for the requested leave dates.",
            "endpoint":    "/tools/calendar_check",
            "method":      "POST",
            "parameters": {
                "employeeId": {"type": "string", "description": "Employee ID"},
                "startDate":  {"type": "string", "description": "Start date YYYY-MM-DD"},
                "endDate":    {"type": "string", "description": "End date YYYY-MM-DD"},
            },
        },
    ],
}


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "UP", "service": "mcp-server"}


@app.get("/.well-known/tools.json")
def get_tool_manifest():
    return TOOL_MANIFEST


@app.post("/tools/policy_rag")
def tool_policy_rag(req: PolicyRagRequest):
    """Retrieve HR policy chunks — mocks OpenSearch hybrid search."""
    logger.info(f"🔧  [MCP] tool=get_leave_policies query='{req.query[:60]}'")
    chunks = retrieve_policies(req.query, req.top_k)
    return {
        "tool":    "get_leave_policies",
        "results": chunks,
        "count":   len(chunks),
    }


@app.post("/tools/leave_balance")
async def tool_leave_balance(req: LeaveBalanceRequest):
    """Proxy to Leave Microservice — check balance."""
    logger.info(f"🔧  [MCP] tool=check_leave_balance emp={req.employeeId} type={req.leaveType}")
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(
                f"{LEAVE_SERVICE_URL}/leave/balance",
                params={"employeeId": req.employeeId, "leaveType": req.leaveType, "year": req.year},
            )
            resp.raise_for_status()
            return {"tool": "check_leave_balance", "result": resp.json()}
        except httpx.HTTPStatusError as e:
            raise HTTPException(e.response.status_code, e.response.text)
        except Exception as e:
            raise HTTPException(503, f"Leave service unavailable: {e}")


@app.post("/tools/leave_apply")
async def tool_leave_apply(req: LeaveApplyRequest):
    """Proxy to Leave Microservice — apply leave."""
    logger.info(f"🔧  [MCP] tool=apply_leave emp={req.employeeId} type={req.leaveType} days={req.numDays}")
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.post(
                f"{LEAVE_SERVICE_URL}/leave/apply",
                json=req.model_dump(),
            )
            resp.raise_for_status()
            return {"tool": "apply_leave", "result": resp.json()}
        except httpx.HTTPStatusError as e:
            raise HTTPException(e.response.status_code, e.response.text)
        except Exception as e:
            raise HTTPException(503, f"Leave service unavailable: {e}")


@app.post("/tools/calendar_check")
def tool_calendar_check(req: CalendarCheckRequest):
    """
    Mock calendar conflict check.
    Mocks: T&A Service on EKS (checks team absences, blackout periods, public holidays)
    """
    logger.info(f"🔧  [MCP] tool=check_calendar emp={req.employeeId} {req.startDate}→{req.endDate}")

    # Mock blackout periods (quarter-end)
    blackout_ranges = [
        ("2025-03-28", "2025-03-31"),
        ("2025-06-28", "2025-06-30"),
        ("2025-09-28", "2025-09-30"),
        ("2025-12-28", "2025-12-31"),
    ]

    try:
        start = date.fromisoformat(req.startDate)
        end   = date.fromisoformat(req.endDate)
    except ValueError:
        return {"tool": "check_calendar", "result": {"conflict": False, "reason": "Invalid dates"}}

    # Check blackout
    for bs, be in blackout_ranges:
        b_start = date.fromisoformat(bs)
        b_end   = date.fromisoformat(be)
        if start <= b_end and end >= b_start:
            return {
                "tool": "check_calendar",
                "result": {
                    "conflict":     True,
                    "conflict_type": "BLACKOUT_PERIOD",
                    "reason":       f"Requested dates overlap with quarter-end blackout ({bs} to {be}). CL not permitted.",
                    "blackout":     {"start": bs, "end": be},
                },
            }

    # Mock public holidays
    public_holidays = ["2025-01-26", "2025-08-15", "2025-10-02", "2025-11-01"]
    overlapping_holidays = [h for h in public_holidays if req.startDate <= h <= req.endDate]

    return {
        "tool": "check_calendar",
        "result": {
            "conflict":           False,
            "team_absence_pct":   12,
            "public_holidays":    overlapping_holidays,
            "note":               "No conflicts found. Leave can be applied." if not overlapping_holidays
                                  else f"Note: {len(overlapping_holidays)} public holiday(s) in range will not be counted as leave days.",
        },
    }
