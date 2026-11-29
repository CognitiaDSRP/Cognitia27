from datetime import datetime, timezone
import csv
from io import StringIO
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import require_admin
from app.db.database import get_db
from app.models.admin_audit import AdminAuditLog
from app.models.attendance import EventAttendance
from app.models.event import Event
from app.models.registration import EventRegistration
from app.models.user import User
from app.schemas.attendance import AttendanceCheckIn, AttendanceEntry, AttendanceSummary, AttendanceUndo

router = APIRouter(prefix="/attendance", tags=["Attendance"])


def _audit(db: Session, admin: User, attendance: EventAttendance, action: str, changed_fields: list[str], details: dict | None = None) -> None:
    db.add(AdminAuditLog(actor_user_id=admin.user_id, target_type="attendance", target_id=str(attendance.attendance_id),
                         action=action, changed_fields=changed_fields, details=details or {}))


def _entry(registration: EventRegistration, attendee: User, attendance: EventAttendance | None) -> dict:
    active = attendance is not None and attendance.undone_at is None
    return {"attendance_id": attendance.attendance_id if attendance else None,
            "registration_id": registration.registration_id, "event_id": registration.event_id,
            "user_id": attendee.user_id, "first_name": attendee.first_name, "last_name": attendee.last_name,
            "email": attendee.email, "phone_number": attendee.phone, "university_id": attendee.university_id,
            "registration_status": registration.status, "registration_source": registration.source,
            "checked_in": active, "checked_in_at": attendance.checked_in_at if active else None,
            "checked_in_by": attendance.checked_in_by if active else None}


@router.get("/events/{event_id}/summary", response_model=AttendanceSummary)
def attendance_summary(event_id: int, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    if db.get(Event, event_id) is None: raise HTTPException(404, "Event not found")
    registered = db.scalar(select(func.count()).select_from(EventRegistration).where(
        EventRegistration.event_id == event_id, EventRegistration.status == "verified")) or 0
    checked_in = db.scalar(select(func.count()).select_from(EventAttendance).where(
        EventAttendance.event_id == event_id, EventAttendance.undone_at.is_(None))) or 0
    return {"event_id": event_id, "registered": registered, "checked_in": checked_in,
            "not_checked_in": max(registered - checked_in, 0)}


@router.get("/events/{event_id}", response_model=list[AttendanceEntry])
def attendance_roster(event_id: int, checked_in: bool | None = None,
                      registration_status: str | None = Query(default=None, alias="status", pattern="^(awaiting_verification|verified|rejected)$"),
                      search: str | None = Query(default=None, max_length=200), limit: int = Query(100, ge=1, le=100),
                      offset: int = Query(0, ge=0), db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    if db.get(Event, event_id) is None: raise HTTPException(404, "Event not found")
    statement = (select(EventRegistration, User, EventAttendance)
        .join(User, User.user_id == EventRegistration.user_id)
        .outerjoin(EventAttendance, EventAttendance.registration_id == EventRegistration.registration_id)
        .where(EventRegistration.event_id == event_id)
        .order_by(EventRegistration.registration_id).limit(limit).offset(offset))
    if registration_status is not None: statement = statement.where(EventRegistration.status == registration_status)
    if checked_in is True: statement = statement.where(EventAttendance.attendance_id.is_not(None), EventAttendance.undone_at.is_(None))
    if checked_in is False:
        statement = statement.where((EventAttendance.attendance_id.is_(None)) | (EventAttendance.undone_at.is_not(None)))
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(User.email.ilike(pattern) | User.first_name.ilike(pattern) |
                                   User.last_name.ilike(pattern) | User.university_id.ilike(pattern))
    return [_entry(registration, attendee, attendance) for registration, attendee, attendance in db.execute(statement).all()]


@router.get("/events/{event_id}/export")
def export_attendance(event_id: int, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    if db.get(Event, event_id) is None: raise HTTPException(404, "Event not found")
    statement = (select(EventRegistration, User, EventAttendance)
        .join(User, User.user_id == EventRegistration.user_id)
        .outerjoin(EventAttendance, EventAttendance.registration_id == EventRegistration.registration_id)
        .where(EventRegistration.event_id == event_id)
        .order_by(EventRegistration.registration_id))
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["registration_id", "user_id", "first_name", "last_name", "email", "phone_number",
                     "university_id", "registration_status", "registration_source", "checked_in", "checked_in_at"])
    for registration, attendee, attendance in db.execute(statement).all():
        entry = _entry(registration, attendee, attendance)
        row = [entry["registration_id"], entry["user_id"], entry["first_name"], entry["last_name"], entry["email"],
               entry["phone_number"] or "", entry["university_id"] or "", entry["registration_status"],
               entry["registration_source"], entry["checked_in"], entry["checked_in_at"] or ""]
        writer.writerow([("'" + value if isinstance(value, str) and value.startswith(("=", "+", "-", "@")) else value) for value in row])
    return Response(content=output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="event-{event_id}-attendance.csv"'})


@router.post("/events/{event_id}/check-in", response_model=AttendanceEntry)
def check_in(event_id: int, data: AttendanceCheckIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    event = db.scalar(select(Event).where(Event.event_id == event_id).with_for_update())
    if event is None: raise HTTPException(404, "Event not found")
    registration = db.scalar(select(EventRegistration).where(
        EventRegistration.registration_id == data.registration_id, EventRegistration.event_id == event_id).with_for_update())
    if registration is None: raise HTTPException(404, "Registration not found for this event")
    if registration.status != "verified": raise HTTPException(409, "Only verified registrations can check in")
    attendee = db.get(User, registration.user_id)
    if attendee is None: raise HTTPException(409, "Attendee profile is unavailable")
    if attendee.account_status != "active": raise HTTPException(409, "Inactive attendees cannot check in")
    try:
        attendance = db.scalar(select(EventAttendance).where(EventAttendance.registration_id == registration.registration_id).with_for_update())
        if attendance is not None and attendance.undone_at is None:
            raise HTTPException(409, "Attendee is already checked in")
        is_recheck = attendance is not None
        if attendance is None:
            attendance = EventAttendance(registration_id=registration.registration_id, event_id=event_id,
                user_id=registration.user_id, checked_in_by=admin.user_id)
            db.add(attendance)
        else:
            attendance.checked_in_at = datetime.now(timezone.utc)
            attendance.checked_in_by = admin.user_id
            attendance.undone_at = None
            attendance.undone_by = None
            attendance.undo_reason = None
        db.flush()
        _audit(db, admin, attendance, "attendance_checked_in_again" if is_recheck else "attendance_checked_in",
               ["checked_in_at", "checked_in_by"])
        db.commit()
        db.refresh(attendance)
        return _entry(registration, attendee, attendance)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Attendee was checked in by another operator") from exc
    except Exception:
        db.rollback()
        raise


@router.patch("/{attendance_id}/undo", response_model=AttendanceEntry)
def undo_check_in(attendance_id: int, data: AttendanceUndo, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    attendance = db.scalar(select(EventAttendance).where(EventAttendance.attendance_id == attendance_id).with_for_update())
    if attendance is None: raise HTTPException(404, "Attendance record not found")
    if attendance.undone_at is not None: raise HTTPException(409, "Check-in has already been undone")
    registration = db.get(EventRegistration, attendance.registration_id)
    attendee = db.get(User, attendance.user_id)
    admin_id = admin.user_id
    attendance.undone_at = datetime.now(timezone.utc)
    attendance.undone_by = admin_id
    attendance.undo_reason = data.reason.strip()
    _audit(db, admin, attendance, "attendance_check_in_undone", ["undone_at", "undone_by", "undo_reason"], {"reason": data.reason.strip()})
    db.commit()
    return _entry(registration, attendee, attendance)
