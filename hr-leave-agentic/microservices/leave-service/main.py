"""
Leave Microservice — Main API
==============================
Mocks: Java Spring Boot Leave Service on EKS (K8s)
Port : 8001

Endpoints:
  GET  /health
  GET  /leave/balance          ?employeeId=E001&leaveType=CL&year=2025
  POST /leave/apply
  POST /leave/cancel
  GET  /leave/applications     ?employeeId=E001
  GET  /leave/types
  GET  /employees/{id}
"""

import os
import uuid
import logging
from datetime import date, datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from db import init_db, get_conn
from kafka_producer import publish_event_sync

# ── Bootstrap ─────────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="HR Leave Microservice",
    description="Mocks Java Spring Boot Leave Service on AWS EKS",
    version="1.0.0",
    docs_url="/swagger-ui",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup():
    init_db()
    logger.info("🚀  Leave Microservice started on port 8001")


# ── Pydantic models ───────────────────────────────────────────────────────────
class LeaveApplyRequest(BaseModel):
    employeeId : str
    leaveType  : str         # CL | SL | EL
    startDate  : str         # YYYY-MM-DD
    endDate    : str
    numDays    : float
    reason     : Optional[str] = None


class LeaveCancelRequest(BaseModel):
    applicationId : str
    employeeId    : str


# ── Helper ────────────────────────────────────────────────────────────────────
def _row_to_dict(row) -> dict:
    return dict(row) if row else {}


# ── Routes ────────────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "UP", "service": "leave-microservice", "timestamp": datetime.utcnow().isoformat()}


@app.get("/leave/types")
def get_leave_types():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM leave_types").fetchall()
    conn.close()
    return [_row_to_dict(r) for r in rows]


@app.get("/leave/balance")
def check_leave_balance(
    employeeId: str = Query(...),
    leaveType:  str = Query(...),
    year:       int = Query(default=2025),
):
    conn = get_conn()
    row = conn.execute(
        """SELECT lb.*, lt.type_name, lt.max_consecutive
           FROM leave_balances lb
           JOIN leave_types lt ON lt.type_code = lb.leave_type
           WHERE lb.employee_id=? AND lb.leave_type=? AND lb.year=?""",
        (employeeId, leaveType, year),
    ).fetchone()
    conn.close()

    if not row:
        raise HTTPException(404, f"Balance not found for {employeeId} / {leaveType} / {year}")

    d = _row_to_dict(row)
    d["available_days"] = d["total_days"] - d["used_days"] - d["pending_days"]
    logger.info(f"✅  Balance check: {employeeId} {leaveType} → {d['available_days']} days available")
    return d


@app.post("/leave/apply")
def apply_leave(req: LeaveApplyRequest):
    conn = get_conn()

    # 1. Fetch balance
    row = conn.execute(
        "SELECT * FROM leave_balances WHERE employee_id=? AND leave_type=? AND year=?",
        (req.employeeId, req.leaveType, 2025),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Leave balance record not found")

    available = row["total_days"] - row["used_days"] - row["pending_days"]
    if available < req.numDays:
        conn.close()
        raise HTTPException(400, {
            "error":      "INSUFFICIENT_BALANCE",
            "message":    f"Requested {req.numDays} days but only {available} days available.",
            "available":  available,
            "requested":  req.numDays,
        })

    # 2. Check max consecutive (policy guard)
    lt_row = conn.execute(
        "SELECT max_consecutive FROM leave_types WHERE type_code=?", (req.leaveType,)
    ).fetchone()
    max_consec = lt_row["max_consecutive"] if lt_row else 999
    if req.numDays > max_consec:
        conn.close()
        raise HTTPException(400, {
            "error":   "EXCEEDS_MAX_CONSECUTIVE",
            "message": f"{req.leaveType} allows max {max_consec} consecutive days.",
        })

    # 3. Create application
    app_id = f"LA-{uuid.uuid4().hex[:8].upper()}"
    now    = datetime.utcnow().isoformat()
    status = "AUTO_APPROVED" if req.numDays <= 1 else "PENDING_APPROVAL"

    conn.execute(
        """INSERT INTO leave_applications
           (application_id, employee_id, leave_type, start_date, end_date,
            num_days, reason, status, applied_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (app_id, req.employeeId, req.leaveType, req.startDate, req.endDate,
         req.numDays, req.reason, status, now),
    )

    # 4. Deduct balance
    conn.execute(
        """UPDATE leave_balances
           SET used_days = used_days + ?
           WHERE employee_id=? AND leave_type=? AND year=?""",
        (req.numDays, req.employeeId, req.leaveType, 2025),
    )
    conn.commit()

    # 5. Fetch updated balance
    updated = conn.execute(
        "SELECT * FROM leave_balances WHERE employee_id=? AND leave_type=? AND year=?",
        (req.employeeId, req.leaveType, 2025),
    ).fetchone()
    new_balance = updated["total_days"] - updated["used_days"] - updated["pending_days"]
    conn.close()

    logger.info(f"✅  Leave applied: {app_id} | {req.employeeId} | {req.leaveType} | {req.numDays}d | status={status}")

    # 6. Publish Kafka event
    publish_event_sync("leave.applied", {
        "applicationId": app_id,
        "employeeId":    req.employeeId,
        "leaveType":     req.leaveType,
        "startDate":     req.startDate,
        "endDate":       req.endDate,
        "numDays":       req.numDays,
        "status":        status,
        "appliedAt":     now,
        "remainingBalance": new_balance,
    })

    return {
        "applicationId":    app_id,
        "employeeId":       req.employeeId,
        "leaveType":        req.leaveType,
        "startDate":        req.startDate,
        "endDate":          req.endDate,
        "numDays":          req.numDays,
        "status":           status,
        "appliedAt":        now,
        "remainingBalance": new_balance,
        "message":          f"Leave {status.replace('_', ' ').lower()}. Application ID: {app_id}",
    }


@app.post("/leave/cancel")
def cancel_leave(req: LeaveCancelRequest):
    conn = get_conn()
    app_row = conn.execute(
        "SELECT * FROM leave_applications WHERE application_id=? AND employee_id=?",
        (req.applicationId, req.employeeId),
    ).fetchone()

    if not app_row:
        conn.close()
        raise HTTPException(404, "Application not found")
    if app_row["status"] == "CANCELLED":
        conn.close()
        raise HTTPException(400, "Already cancelled")

    now = datetime.utcnow().isoformat()
    conn.execute(
        "UPDATE leave_applications SET status='CANCELLED', cancelled_at=? WHERE application_id=?",
        (now, req.applicationId),
    )
    # Restore balance
    conn.execute(
        """UPDATE leave_balances
           SET used_days = MAX(0, used_days - ?)
           WHERE employee_id=? AND leave_type=? AND year=?""",
        (app_row["num_days"], req.employeeId, app_row["leave_type"], 2025),
    )
    conn.commit()
    conn.close()

    publish_event_sync("leave.cancelled", {
        "applicationId": req.applicationId,
        "employeeId":    req.employeeId,
        "numDays":       app_row["num_days"],
        "cancelledAt":   now,
    })

    return {"applicationId": req.applicationId, "status": "CANCELLED", "cancelledAt": now}


@app.get("/leave/applications")
def get_applications(employeeId: str = Query(...)):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM leave_applications WHERE employee_id=? ORDER BY applied_at DESC",
        (employeeId,),
    ).fetchall()
    conn.close()
    return [_row_to_dict(r) for r in rows]


@app.get("/employees/{employee_id}")
def get_employee(employee_id: str):
    conn = get_conn()
    row = conn.execute(
        "SELECT employee_id, name, email, department, manager_id, status, joined_date FROM employees WHERE employee_id=?",
        (employee_id,),
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Employee not found")
    return _row_to_dict(row)
