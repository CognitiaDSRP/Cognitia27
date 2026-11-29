from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.event import Event
from app.models.registration import EventRegistration
from app.models.team import Team
from app.models.team_info import Team_Info
from app.models.user import User
from app.repositories.team import TeamRepository
from app.repositories.team_info import TeamInfoRepository
from app.schemas.team import TeamCreate
from app.schemas.team_info import TeamInfoCreate


def create_team(db: Session, user: User, event_id: int, name: str) -> Team:
    event = db.scalar(select(Event).where(Event.event_id == event_id).with_for_update())
    if event is None: raise HTTPException(404, "Event not found")
    if event.max_team_size <= 1: raise HTTPException(400, "This is an individual event")
    registration = db.scalar(select(EventRegistration).where(EventRegistration.event_id == event_id, EventRegistration.user_id == user.user_id))
    if registration is None or registration.status == "rejected": raise HTTPException(400, "Register for this event first")
    existing = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(Team_Info.user_id == user.user_id, Team.event_id == event_id))
    if existing:
        team = db.get(Team, existing.team_id)
        count = db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team.team_id)) or 0
        if team.leader_id == user.user_id and count == 1:
            team.team_name = name.strip()
            return team
        raise HTTPException(409, "Already belongs to a team for this event")
    if db.scalar(select(Team.team_id).where(Team.event_id == event_id, Team.leader_id == user.user_id)):
        raise HTTPException(409, "Already leads a team for this event")
    team = TeamRepository(db).create(TeamCreate(event_id=event_id, name=name), leader_id=user.user_id)
    TeamInfoRepository(db).create(TeamInfoCreate(team_id=team.team_id, user_id=user.user_id))
    return team


def join_team(db: Session, user: User, join_code: str) -> Team:
    team = db.scalar(select(Team).where(Team.join_code == join_code.upper()))
    if team is None: raise HTTPException(404, "Invalid join code")
    # Locking the event serializes joins across teams, preventing capacity races.
    event = db.scalar(select(Event).where(Event.event_id == team.event_id).with_for_update())
    if event is None: raise HTTPException(404, "Event not found")
    registration = db.scalar(select(EventRegistration).where(EventRegistration.user_id == user.user_id, EventRegistration.event_id == event.event_id))
    if registration is None or registration.status == "rejected": raise HTTPException(400, "Register for this event before joining a team")
    existing = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(Team_Info.user_id == user.user_id, Team.event_id == event.event_id))
    if existing:
        if existing.team_id == team.team_id: return team
        raise HTTPException(409, "Already belongs to another team for this event")
    count = db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team.team_id)) or 0
    if count >= event.max_team_size: raise HTTPException(409, "Team is full")
    TeamInfoRepository(db).create(TeamInfoCreate(team_id=team.team_id, user_id=user.user_id))
    return team


def serialize_team(db: Session, team: Team) -> dict:
    event = db.get(Event, team.event_id)
    rows = db.execute(select(Team_Info, User).join(User, User.user_id == Team_Info.user_id).where(Team_Info.team_id == team.team_id).order_by(Team_Info.user_id)).all()
    members = [{"id": user.user_id, "first_name": user.first_name, "last_name": user.last_name, "role": user.role} for _, user in rows]
    return {"id": team.team_id, "name": team.team_name, "join_code": team.join_code, "event_id": team.event_id,
            "leader_id": team.leader_id, "min_team_size": event.min_team_size, "max_team_size": event.max_team_size,
            "members_count": len(members), "is_valid": len(members) >= event.min_team_size, "members": members}
