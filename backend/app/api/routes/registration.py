from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_admin
from app.db.database import get_db
from app.models.event import Event
from app.models.registration import EventRegistration
from app.models.team import Team
from app.models.team_info import Team_Info
from app.models.user import User
from app.models.admin_audit import AdminAuditLog
from app.models.checkout import Checkout
from app.models.transaction import Transaction
from app.models.attendance import EventAttendance
from app.repositories.registration import RegistrationRepository
from app.schemas.registration import AdminRegistrationCreate, EventRegistrationCreate, EventRegistrationResponse, RegistrationCreate
from app.schemas.onsite import OnSpotRegistrationCreate, OnSpotRegistrationResponse
from app.services.team import create_team
from secrets import token_hex

router = APIRouter(prefix="/registrations", tags=["Event Registrations"])


def _audit_registration(db: Session, actor: User, registration: EventRegistration, action: str, changed_fields: list[str]) -> None:
    db.add(AdminAuditLog(actor_user_id=actor.user_id, target_type="registration",
                         target_id=str(registration.registration_id), action=action,
                         changed_fields=changed_fields))


def _event_is_live(event: Event) -> bool:
    now = datetime.now(timezone.utc)
    start, end = event.start_time, event.end_time
    if event.status != "published" or start is None or end is None: return False
    if start.tzinfo is None: start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None: end = end.replace(tzinfo=timezone.utc)
    return start <= now <= end


def _open(event: Event) -> bool:
    now = datetime.now(timezone.utc)
    start, end = event.registration_start_date, event.registration_end_date
    if start is None or end is None: return False
    if start.tzinfo is None: start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None: end = end.replace(tzinfo=timezone.utc)
    return event.status == "published" and start <= now < end


@router.post("/", response_model=EventRegistrationResponse, status_code=201)
def create_registration(data: RegistrationCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not user.phone or not user.school_name: raise HTTPException(400, "Complete your profile before registering")
    event = db.get(Event, data.event_id)
    if event is None: raise HTTPException(404, "Event not found")
    if not _open(event): raise HTTPException(400, "Event registration is not open")
    if event.fees > 0: raise HTTPException(409, "Paid event registration must use checkout")
    try:
        record = RegistrationRepository(db).create(EventRegistrationCreate(event_id=event.event_id, user_id=user.user_id))
        db.flush()
        record.status = "verified"
        if event.max_team_size > 1:
            create_team(db, user, event.event_id, f"{user.first_name} {user.last_name}'s Team".strip())
        db.commit()
        db.refresh(record)
        return record
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Already registered for this event") from exc
    except Exception:
        db.rollback()
        raise


@router.post("/admin", response_model=EventRegistrationResponse, status_code=201)
def admin_create_registration(data: AdminRegistrationCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Register an existing attendee for an open free event."""
    attendee = db.get(User, data.user_id)
    if attendee is None: raise HTTPException(404, "Attendee not found")
    if attendee.account_status != "active": raise HTTPException(409, "Inactive attendees cannot be registered")
    if not attendee.phone or not attendee.school_name: raise HTTPException(400, "Attendee profile must include phone and school")
    event = db.scalar(select(Event).where(Event.event_id == data.event_id).with_for_update())
    if event is None: raise HTTPException(404, "Event not found")
    if not _open(event): raise HTTPException(400, "Event registration is not open")
    if event.fees > 0: raise HTTPException(409, "Paid event registrations must use the attendee checkout flow")
    try:
        record = RegistrationRepository(db).create(EventRegistrationCreate(event_id=event.event_id, user_id=attendee.user_id))
        db.flush()
        record.status = "verified"
        record.source = "admin"
        if event.max_team_size > 1:
            create_team(db, attendee, event.event_id, f"{attendee.first_name} {attendee.last_name}'s Team".strip())
        db.flush()
        _audit_registration(db, admin, record, "admin_registration_created", ["event_id", "user_id", "status"])
        db.commit()
        db.refresh(record)
        return record
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Attendee is already registered for this event") from exc
    except Exception:
        db.rollback()
        raise


@router.post("/on-spot", response_model=OnSpotRegistrationResponse, status_code=201)
def create_on_spot_registration(data: OnSpotRegistrationCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Register at the venue during the event and record any collected fee."""
    event = db.scalar(select(Event).where(Event.event_id == data.event_id).with_for_update())
    if event is None: raise HTTPException(404, "Event not found")
    if not _event_is_live(event): raise HTTPException(409, "On-spot registration is only available while the event is in progress")
    attendee = db.get(User, data.user_id)
    if attendee is None: raise HTTPException(404, "Attendee not found")
    if attendee.account_status != "active": raise HTTPException(409, "Inactive attendees cannot be registered")
    if not attendee.phone or not attendee.school_name: raise HTTPException(400, "Attendee profile must include phone and school")
    if event.fees > 0:
        if data.payment_method is None: raise HTTPException(422, "Payment method is required for a paid event")
        if data.payment_method == "upi" and not data.payment_reference:
            raise HTTPException(422, "UPI payment reference is required")
        if data.payment_method == "upi" and len(data.payment_reference.strip()) < 6:
            raise HTTPException(422, "UPI payment reference must contain at least 6 characters")
    elif data.payment_method is not None or data.payment_reference is not None or data.payment_image_url is not None:
        raise HTTPException(422, "Payment details are not accepted for a free event")
    try:
        record = RegistrationRepository(db).create(EventRegistrationCreate(event_id=event.event_id, user_id=attendee.user_id))
        db.flush()
        record.status = "verified"
        record.source = "onsite"
        order_id = None
        transaction = None
        if event.fees > 0:
            order_id = "ONSITE-" + token_hex(16).upper()
            checkout = Checkout(order_id=order_id, user_id=attendee.user_id, event_ids=[event.event_id],
                                team_names={}, amount=event.fees, status="verified")
            transaction = Transaction(user_id=attendee.user_id, amount=event.fees, utr=data.payment_reference,
                payment_image_url=str(data.payment_image_url) if data.payment_image_url else None,
                order_id=order_id, order_status="verified", reviewed_by=admin.user_id,
                reviewed_at=datetime.now(timezone.utc), review_reason=f"On-site payment recorded via {data.payment_method}",
                payment_method=data.payment_method)
            db.add_all([checkout, transaction])
        if event.max_team_size > 1:
            create_team(db, attendee, event.event_id, f"{attendee.first_name} {attendee.last_name}'s Team".strip())
        db.flush()
        _audit_registration(db, admin, record, "admin_onsite_registration_created",
                            ["event_id", "user_id", "status", "source", "payment_method"] if transaction else
                            ["event_id", "user_id", "status", "source"])
        db.commit()
        db.refresh(record)
        if transaction is not None: db.refresh(transaction)
        return {"registration": record, "transaction_id": transaction.transaction_id if transaction else None,
                "order_id": order_id, "amount_collected": event.fees, "payment_method": data.payment_method}
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Attendee is already registered or payment reference is already used") from exc
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[EventRegistrationResponse])
def list_registrations(event_id: int | None = Query(default=None, gt=0), registration_status: str | None = Query(default=None, alias="status", pattern="^(awaiting_verification|verified|rejected)$"),
                       user_id: UUID | None = None, limit: int = Query(20, ge=1, le=100),
                       offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    statement = select(EventRegistration).order_by(EventRegistration.registration_id).limit(limit).offset(offset)
    if user.role != "admin": statement = statement.where(EventRegistration.user_id == user.user_id)
    if event_id is not None: statement = statement.where(EventRegistration.event_id == event_id)
    if registration_status is not None: statement = statement.where(EventRegistration.status == registration_status)
    if user_id is not None:
        if user.role != "admin" and user_id != user.user_id: raise HTTPException(403, "Admin access required to filter another attendee")
        statement = statement.where(EventRegistration.user_id == user_id)
    return list(db.scalars(statement).all())


@router.get("/me")
def my_registrations_alias(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(select(EventRegistration, Event).join(Event, Event.event_id == EventRegistration.event_id)
                      .where(EventRegistration.user_id == user.user_id)
                      .order_by(EventRegistration.registration_id)).all()
    results = []
    for registration, event in rows:
        membership = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(
            Team_Info.user_id == user.user_id, Team.event_id == event.event_id))
        team = db.get(Team, membership.team_id) if membership else None
        results.append({"registration_id": registration.registration_id, "event_id": event.event_id,
            "event_name": event.name, "category": event.category, "registration_status": registration.status,
            "team": ({"team_name": team.team_name,
                      "join_code": team.join_code if team.leader_id == user.user_id else None} if team else None)})
    return results


@router.get("/{registration_id}", response_model=EventRegistrationResponse)
def get_registration(registration_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    registration = db.get(EventRegistration, registration_id)
    if registration is None: raise HTTPException(404, "Registration not found")
    if registration.user_id != user.user_id and user.role != "admin": raise HTTPException(403, "Registration owner or admin required")
    return registration


@router.delete("/{registration_id}", status_code=204)
def delete_registration(registration_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    registration = db.get(EventRegistration, registration_id)
    if registration is None: raise HTTPException(404, "Registration not found")
    if registration.user_id != user.user_id and user.role != "admin": raise HTTPException(403, "Registration owner or admin required")
    attendance = db.scalar(select(EventAttendance.attendance_id).where(EventAttendance.registration_id == registration_id))
    if attendance is not None: raise HTTPException(409, "Registration has attendance history and cannot be deleted")
    membership = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(Team_Info.user_id == registration.user_id, Team.event_id == registration.event_id))
    if membership:
        team = db.get(Team, membership.team_id)
        count = db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team.team_id)) or 0
        if team.leader_id == registration.user_id and count > 1: raise HTTPException(409, "Transfer leadership or disband the team before unregistering")
        if team.leader_id == registration.user_id: db.delete(team)
        else:
            event = db.get(Event, team.event_id)
            if count - 1 < event.min_team_size: raise HTTPException(409, "Unregistering would put the team below its minimum size")
            db.delete(membership)
    db.delete(registration)
    if user.role == "admin": _audit_registration(db, user, registration, "admin_registration_deleted", [])
    db.commit()
    return Response(status_code=204)
