from datetime import datetime, timezone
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
from app.repositories.registration import RegistrationRepository
from app.schemas.registration import EventRegistrationCreate, EventRegistrationResponse, RegistrationCreate
from app.services.team import create_team

router = APIRouter(prefix="/registrations", tags=["Event Registrations"])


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


@router.get("/", response_model=list[EventRegistrationResponse])
def list_registrations(event_id: int | None = Query(default=None, gt=0), limit: int = Query(20, ge=1, le=100),
                       offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    statement = select(EventRegistration).order_by(EventRegistration.registration_id).limit(limit).offset(offset)
    if user.role != "admin": statement = statement.where(EventRegistration.user_id == user.user_id)
    if event_id is not None: statement = statement.where(EventRegistration.event_id == event_id)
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
    db.commit()
    return Response(status_code=204)
