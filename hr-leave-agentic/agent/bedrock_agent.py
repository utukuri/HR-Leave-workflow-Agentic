"""
AWS Bedrock AgentCore — ReAct Agent (Mock + Real)
===================================================
Mocks: AWS Bedrock Agents with Claude Sonnet via AgentCore
Actual: Pure Python ReAct loop calling Claude via Anthropic SDK
        OR a fully deterministic mock when ANTHROPIC_API_KEY=MOCK

ReAct Loop Steps:
  1. Thought   — agent reasons about what to do next
  2. Action    — agent calls a tool via MCP
  3. Observation — tool result fed back
  4. Repeat until Final Answer
"""

import os
import json
import logging
import asyncio
import re
from datetime import date, timedelta
from typing import AsyncIterator, Callable
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "MOCK")
MCP_SERVER_URL    = os.getenv("MCP_SERVER_URL", "http://localhost:8003")
MAX_ITERATIONS    = 6   # Safety limit on ReAct loop

# ── Tool definitions for Claude's tool_use API ──────────────────────────────
TOOLS = [
    {
        "name":        "get_leave_policies",
        "description": "Retrieve relevant HR leave policy chunks from the knowledge base. Always call this FIRST to check eligibility rules before doing anything else.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural language query about leave policy rules"},
                "top_k": {"type": "integer", "description": "Number of chunks to return", "default": 5},
            },
            "required": ["query"],
        },
    },
    {
        "name":        "check_leave_balance",
        "description": "Check how many leave days the employee has available. Call this after confirming eligibility.",
        "input_schema": {
            "type": "object",
            "properties": {
                "employeeId": {"type": "string", "description": "Employee ID e.g. E001"},
                "leaveType":  {"type": "string", "description": "CL for Casual Leave, SL for Sick, EL for Earned"},
                "year":       {"type": "integer", "description": "Year, default 2025"},
            },
            "required": ["employeeId", "leaveType"],
        },
    },
    {
        "name":        "check_calendar",
        "description": "Check for blackout periods, public holidays, and team conflicts for the requested dates.",
        "input_schema": {
            "type": "object",
            "properties": {
                "employeeId": {"type": "string"},
                "startDate":  {"type": "string", "description": "YYYY-MM-DD"},
                "endDate":    {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["employeeId", "startDate", "endDate"],
        },
    },
    {
        "name":        "apply_leave",
        "description": "Submit the leave application. Only call this after confirming eligibility, balance, and no calendar conflicts.",
        "input_schema": {
            "type": "object",
            "properties": {
                "employeeId": {"type": "string"},
                "leaveType":  {"type": "string"},
                "startDate":  {"type": "string", "description": "YYYY-MM-DD"},
                "endDate":    {"type": "string", "description": "YYYY-MM-DD"},
                "numDays":    {"type": "number"},
                "reason":     {"type": "string"},
            },
            "required": ["employeeId", "leaveType", "startDate", "endDate", "numDays"],
        },
    },
]

SYSTEM_PROMPT = """You are an intelligent HR Leave Assistant for GlobalCorp. Your job is to help employees apply for leave by following company policy and checking their balance.

CRITICAL RULES:
1. ALWAYS call get_leave_policies FIRST to retrieve the relevant policy.
2. THEN call check_leave_balance to verify the employee has enough days.
3. THEN call check_calendar to ensure no conflicts.
4. ONLY THEN call apply_leave to submit the application.
5. Always cite the specific policy sections in your final response.
6. Be conversational, professional, and empathetic.

When you have completed all steps, provide a clear summary including:
- Whether the leave was applied successfully
- Application ID
- Leave dates and number of days
- Remaining balance after deduction
- Any manager approval requirements
- Relevant policy citations
"""


# ── MCP Tool Executor ─────────────────────────────────────────────────────────
async def call_mcp_tool(tool_name: str, tool_input: dict) -> dict:
    """Call the MCP server to execute a tool."""
    endpoint_map = {
        "get_leave_policies":  "/tools/policy_rag",
        "check_leave_balance": "/tools/leave_balance",
        "check_calendar":      "/tools/calendar_check",
        "apply_leave":         "/tools/leave_apply",
    }
    endpoint = endpoint_map.get(tool_name)
    if not endpoint:
        return {"error": f"Unknown tool: {tool_name}"}

    # Remap input keys for MCP API
    if tool_name == "get_leave_policies":
        payload = {"query": tool_input.get("query", ""), "top_k": tool_input.get("top_k", 5)}
    else:
        payload = tool_input

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(f"{MCP_SERVER_URL}{endpoint}", json=payload)
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        logger.error(f"MCP tool call failed ({tool_name}): {e}")
        return {"error": str(e), "tool": tool_name}


# ── Mock Agent (no API key) ───────────────────────────────────────────────────
async def run_mock_agent(
    employee_id: str,
    message:     str,
    emit:        Callable[[dict], None],
) -> str:
    """Deterministic mock ReAct agent — works without any API key."""

    # Detect leave type and days from message
    days = 3
    for m in re.finditer(r"(\d+)\s*day", message.lower()):
        days = int(m.group(1))

    leave_type = "CL"
    if any(w in message.lower() for w in ["sick", "medical", "health"]):
        leave_type = "SL"
    elif any(w in message.lower() for w in ["annual", "earned", "vacation"]):
        leave_type = "EL"

    today     = date.today()
    start     = today + timedelta(days=2)
    end       = start + timedelta(days=days - 1)
    start_str = start.isoformat()
    end_str   = end.isoformat()

    steps = [
        {
            "step":   1,
            "type":   "thought",
            "content": f"I need to help {employee_id} apply {leave_type} for {days} days. Let me first check the HR policy, then verify balance, check calendar, and finally apply.",
        },
        {
            "step":   2,
            "type":   "action",
            "tool":   "get_leave_policies",
            "input":  {"query": f"casual leave eligibility max days application procedure", "top_k": 5},
        },
        {
            "step":   3,
            "type":   "action",
            "tool":   "check_leave_balance",
            "input":  {"employeeId": employee_id, "leaveType": leave_type, "year": 2025},
        },
        {
            "step":   4,
            "type":   "action",
            "tool":   "check_calendar",
            "input":  {"employeeId": employee_id, "startDate": start_str, "endDate": end_str},
        },
        {
            "step":   5,
            "type":   "action",
            "tool":   "apply_leave",
            "input":  {
                "employeeId": employee_id,
                "leaveType":  leave_type,
                "startDate":  start_str,
                "endDate":    end_str,
                "numDays":    float(days),
                "reason":     "Personal work",
            },
        },
    ]

    observations = {}
    for step in steps:
        emit(step)
        await asyncio.sleep(0.5)

        if step["type"] == "action":
            result = await call_mcp_tool(step["tool"], step["input"])
            obs    = {"step": step["step"], "type": "observation", "tool": step["tool"], "result": result}
            observations[step["tool"]] = result
            emit(obs)
            await asyncio.sleep(0.4)

    # Build final answer
    apply_result = observations.get("apply_leave", {}).get("result", {})
    balance_data = observations.get("check_leave_balance", {}).get("result", {})
    policy_data  = observations.get("get_leave_policies", {}).get("results", [])
    citations    = [c.get("citation", "") for c in policy_data[:3] if c.get("citation")]

    if apply_result.get("applicationId"):
        app_id       = apply_result["applicationId"]
        remaining    = apply_result.get("remainingBalance", "N/A")
        status       = apply_result.get("status", "PENDING")
        answer = (
            f"✅ **Leave Applied Successfully!**\n\n"
            f"**Application ID**: {app_id}\n"
            f"**Leave Type**: Casual Leave ({leave_type})\n"
            f"**Duration**: {start_str} to {end_str} ({days} days)\n"
            f"**Status**: {status.replace('_', ' ').title()}\n"
            f"**Remaining CL Balance**: {remaining} days\n\n"
            f"{'⚠️ *Manager approval required within 24 hours.*' if days > 1 else '✅ *Auto-approved (1-day leave).*'}\n\n"
            f"**Policy References**:\n" + "\n".join(f"• {c}" for c in citations)
        )
    else:
        error = apply_result.get("detail", {})
        if isinstance(error, dict):
            answer = f"❌ **Leave application failed**: {error.get('message', 'Unknown error')}"
        else:
            answer = f"❌ **Leave application failed**: {error}"

    final = {"step": len(steps) + 1, "type": "final_answer", "content": answer, "citations": citations}
    emit(final)
    return answer


# ── Real Claude ReAct Agent ────────────────────────────────────────────────────
async def run_claude_agent(
    employee_id: str,
    message:     str,
    emit:        Callable[[dict], None],
) -> str:
    """Full ReAct loop using Claude tool_use API."""
    import anthropic

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    messages = [
        {"role": "user", "content": f"Employee ID: {employee_id}\n\nRequest: {message}"}
    ]

    step_num    = 0
    final_text  = ""
    all_citations = []

    for iteration in range(MAX_ITERATIONS):
        step_num += 1

        response = client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        # Process response blocks
        for block in response.content:
            if block.type == "text" and block.text.strip():
                # Thought / reasoning
                emit({"step": step_num, "type": "thought", "content": block.text.strip()})
                await asyncio.sleep(0.3)
                step_num += 1

            elif block.type == "tool_use":
                # Action
                emit({
                    "step":  step_num,
                    "type":  "action",
                    "tool":  block.name,
                    "input": block.input,
                })
                await asyncio.sleep(0.4)
                step_num += 1

                # Execute tool via MCP
                tool_result = await call_mcp_tool(block.name, block.input)

                # Collect citations
                if block.name == "get_leave_policies":
                    for chunk in tool_result.get("results", []):
                        if chunk.get("citation"):
                            all_citations.append(chunk["citation"])

                # Observation
                emit({
                    "step":   step_num,
                    "type":   "observation",
                    "tool":   block.name,
                    "result": tool_result,
                })
                await asyncio.sleep(0.3)
                step_num += 1

                # Add tool result to messages
                messages.append({"role": "assistant", "content": response.content})
                messages.append({
                    "role": "user",
                    "content": [{
                        "type":        "tool_result",
                        "tool_use_id": block.id,
                        "content":     json.dumps(tool_result),
                    }],
                })

        # Check if done
        if response.stop_reason == "end_turn":
            for block in response.content:
                if hasattr(block, "text"):
                    final_text = block.text
            break

        if response.stop_reason != "tool_use":
            break

    emit({"step": step_num, "type": "final_answer", "content": final_text, "citations": all_citations[:5]})
    return final_text


# ── Public entry point ─────────────────────────────────────────────────────────
async def run_agent(
    employee_id: str,
    message:     str,
    emit:        Callable[[dict], None],
) -> str:
    """Route to real or mock agent based on API key."""
    if ANTHROPIC_API_KEY == "MOCK" or not ANTHROPIC_API_KEY:
        logger.info("🤖  Running MOCK ReAct agent (set ANTHROPIC_API_KEY for real Claude)")
        return await run_mock_agent(employee_id, message, emit)
    else:
        logger.info("🤖  Running REAL Claude ReAct agent via Anthropic API")
        return await run_claude_agent(employee_id, message, emit)
