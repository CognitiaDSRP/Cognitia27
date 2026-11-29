from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.auth import get_current_user
from app.db.database import get_db
from app.models.event import Event
from app.models.registration import EventRegistration
from app.models.team import Team
from app.models.team_info import Team_Info
from app.models.user import User

router = APIRouter(prefix="/registrations", tags=["Event Registrations"])


@router.get("/me")
def my_registrations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(select(EventRegistration, Event).join(Event, Event.event_id == EventRegistration.event_id).where(EventRegistration.user_id == user.user_id)).all()
    result = []
    for registration, event in rows:
        membership = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(Team_Info.user_id == user.user_id, Team.event_id == event.event_id))
        team = db.get(Team, membership.team_id) if membership else None
        result.append({"registration_id": registration.registration_id, "event_id": event.event_id,
                       "event_name": event.name, "category": event.category, "registration_status": registration.status,
                       "team": ({"team_id": team.team_id, "team_name": team.team_name,
                                 "join_code": team.join_code if team.leader_id == user.user_id else None} if team else None)})
    return result
