from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from app.api.deps import require_admin
from app.db.database import get_db
from app.models.admin_audit import AdminAuditLog
from app.models.attendance import EventAttendance
from app.models.checkout import Checkout
from app.models.event import Event
from app.models.registration import EventRegistration
from app.models.team import Team
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.admin import AdminAuditEntry

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])


@router.get("/overview")
def admin_overview(event_id: int | None = Query(default=None, gt=0),
                   submitted_after: datetime | None = None, submitted_before: datetime | None = None,
                   db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    if event_id is not None and db.get(Event, event_id) is None:
        raise HTTPException(404, "Event not found")
    if submitted_after is not None and submitted_before is not None and submitted_after > submitted_before:
        raise HTTPException(422, "submitted_after must be earlier than submitted_before")

    user_total = db.scalar(select(func.count()).select_from(User)) or 0
    active_users = db.scalar(select(func.count()).select_from(User).where(User.account_status == "active")) or 0
    event_total = db.scalar(select(func.count()).select_from(Event)) or 0
    published_events = db.scalar(select(func.count()).select_from(Event).where(Event.status == "published")) or 0

    registrations = select(EventRegistration.status, func.count()).group_by(EventRegistration.status)
    teams = select(func.count()).select_from(Team)
    attendance = select(func.count()).select_from(EventAttendance).where(EventAttendance.undone_at.is_(None))
    if event_id is not None:
        registrations = registrations.where(EventRegistration.event_id == event_id)
        teams = teams.where(Team.event_id == event_id)
        attendance = attendance.where(EventAttendance.event_id == event_id)
    registration_counts = {status: count for status, count in db.execute(registrations).all()}
    team_count = db.scalar(teams) or 0
    checked_in_count = db.scalar(attendance) or 0

    transaction_query = select(Transaction.order_status, func.count(), func.coalesce(func.sum(Transaction.amount), 0)).group_by(Transaction.order_status)
    if event_id is not None:
        event_orders = select(Checkout.order_id).where(cast(Checkout.event_ids, JSONB).contains([event_id]))
        transaction_query = transaction_query.where(Transaction.order_id.in_(event_orders))
    if submitted_after is not None: transaction_query = transaction_query.where(Transaction.timestamp >= submitted_after)
    if submitted_before is not None: transaction_query = transaction_query.where(Transaction.timestamp <= submitted_before)
    payments = {status: {"count": count, "amount": amount} for status, count, amount in db.execute(transaction_query).all()}
    pending_count = sum((payments.get(status, {}).get("count", 0) for status in ("pending", "awaiting_verification")))
    pending_amount = sum((payments.get(status, {}).get("amount", Decimal("0")) for status in ("pending", "awaiting_verification")), Decimal("0"))

    return {"users": {"total": user_total, "active": active_users, "inactive": user_total - active_users},
            "events": {"total": event_total, "published": published_events},
            "selected_event_id": event_id,
            "registrations": {"total": sum(registration_counts.values()), "by_status": registration_counts},
            "teams": {"total": team_count},
            "attendance": {"checked_in": checked_in_count},
            "payments": {"by_status": payments, "pending_review_count": pending_count,
                         "pending_review_amount": pending_amount}}


@router.get("/audit-logs", response_model=list[AdminAuditEntry])
def list_admin_audit_logs(target_type: str | None = Query(default=None, max_length=40),
                          target_id: str | None = Query(default=None, max_length=100),
                          action: str | None = Query(default=None, max_length=60),
                          created_after: datetime | None = None, created_before: datetime | None = None,
                          limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
                          db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    if created_after is not None and created_before is not None and created_after > created_before:
        raise HTTPException(422, "created_after must be earlier than created_before")
    statement = select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc(), AdminAuditLog.audit_id.desc()).limit(limit).offset(offset)
    if target_type is not None: statement = statement.where(AdminAuditLog.target_type == target_type)
    if target_id is not None: statement = statement.where(AdminAuditLog.target_id == target_id)
    if action is not None: statement = statement.where(AdminAuditLog.action == action)
    if created_after is not None: statement = statement.where(AdminAuditLog.created_at >= created_after)
    if created_before is not None: statement = statement.where(AdminAuditLog.created_at <= created_before)
    return list(db.scalars(statement).all())
