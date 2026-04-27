"""
Notification Service
=====================
Mocks: Email / SMS / Teams notifications triggered by Kafka events

Subscribes to Kafka topics via HTTP push from the Leave Microservice.
In production: Kafka consumer group → SES / SNS / Teams webhook
"""

import logging
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="HR Notification Service",
    description="Mocks email/SMS/Teams notifications on Kafka events",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory notification log (mocks DynamoDB / CloudWatch)
notification_log: list[dict] = []


class KafkaEvent(BaseModel):
    topic:        str
    payload:      dict[str, Any]
    published_at: str
    offset:       int = 0


def send_email_mock(to: str, subject: str, body: str):
    """Mock SES email send."""
    entry = {
        "channel":    "EMAIL",
        "to":         to,
        "subject":    subject,
        "body":       body,
        "sent_at":    datetime.utcnow().isoformat(),
    }
    notification_log.append(entry)
    logger.info(f"📧  [MOCK EMAIL] To: {to} | Subject: {subject}")
    logger.info(f"    Body: {body[:200]}")
    return entry


def send_teams_mock(channel: str, message: str):
    """Mock Microsoft Teams / Slack webhook."""
    entry = {
        "channel":    "TEAMS",
        "to":         channel,
        "message":    message,
        "sent_at":    datetime.utcnow().isoformat(),
    }
    notification_log.append(entry)
    logger.info(f"💬  [MOCK TEAMS] Channel: {channel} | {message[:150]}")
    return entry


# ── Kafka event handlers ──────────────────────────────────────────────────────
def handle_leave_applied(payload: dict):
    emp_id  = payload.get("employeeId", "Unknown")
    lt      = payload.get("leaveType", "?")
    days    = payload.get("numDays", 0)
    start   = payload.get("startDate", "")
    end     = payload.get("endDate", "")
    app_id  = payload.get("applicationId", "")
    balance = payload.get("remainingBalance", 0)
    status  = payload.get("status", "")

    # Email to employee
    send_email_mock(
        to=f"{emp_id.lower()}@globalcorp.com",
        subject=f"Leave Application Confirmed — {app_id}",
        body=(
            f"Dear {emp_id},\n\n"
            f"Your {lt} application for {days} day(s) ({start} to {end}) "
            f"has been submitted.\n"
            f"Status: {status}\n"
            f"Application ID: {app_id}\n"
            f"Remaining {lt} balance: {balance} days\n\n"
            f"For queries, contact hr-support@globalcorp.com\n\n"
            f"GlobalCorp HR Team"
        ),
    )

    # Email to manager
    send_email_mock(
        to="manager@globalcorp.com",
        subject=f"[Action Required] Leave Request from {emp_id} — {app_id}",
        body=(
            f"Dear Manager,\n\n"
            f"Employee {emp_id} has applied for {lt}: {days} day(s) "
            f"from {start} to {end}.\n"
            f"Application ID: {app_id} | Status: {status}\n\n"
            f"Please review and approve via the HR portal.\n\n"
            f"GlobalCorp HR Team"
        ),
    )

    # Teams notification
    send_teams_mock(
        channel="#hr-alerts",
        message=(
            f"🏖️ Leave Applied | {emp_id} requested {days}d {lt} "
            f"({start}→{end}) | App: {app_id} | Status: {status}"
        ),
    )


def handle_leave_cancelled(payload: dict):
    emp_id = payload.get("employeeId", "Unknown")
    app_id = payload.get("applicationId", "")
    days   = payload.get("numDays", 0)

    send_email_mock(
        to=f"{emp_id.lower()}@globalcorp.com",
        subject=f"Leave Cancellation Confirmed — {app_id}",
        body=(
            f"Dear {emp_id},\n\n"
            f"Your leave application {app_id} has been cancelled. "
            f"{days} day(s) restored to your balance.\n\n"
            f"GlobalCorp HR Team"
        ),
    )


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "UP", "service": "notification-service"}


@app.post("/internal/events")
async def receive_kafka_event(event: KafkaEvent):
    """Internal endpoint consumed by Kafka event push (mock consumer)."""
    logger.info(f"📩  Event received: topic={event.topic} offset={event.offset}")

    handlers = {
        "leave.applied":   handle_leave_applied,
        "leave.cancelled": handle_leave_cancelled,
    }

    handler = handlers.get(event.topic)
    if handler:
        handler(event.payload)
        return {"processed": True, "topic": event.topic}
    else:
        logger.warning(f"⚠️  No handler for topic: {event.topic}")
        return {"processed": False, "reason": "no_handler"}


@app.get("/notifications")
def get_notifications(limit: int = 20):
    """View recent notifications (mock CloudWatch / audit log)."""
    return notification_log[-limit:]
