from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.models.event import Event
from app.models.registration import EventRegistration
from app.models.team import Team
from app.models.team_info import Team_Info
from app.models.user import User
from app.repositories.team_info import TeamInfoRepository
from app.schemas.team_info import TeamInfoCreate


def join_team(db: Session, user: User, join_code: str) -> Team_Info:
    team = db.scalar(select(Team).where(Team.join_code == join_code.upper()))
    if team is None: raise HTTPException(404, "Invalid join code")
    # Lock the event row to serialize concurrent joins across all teams for that event.
    event = db.scalar(select(Event).where(Event.event_id == team.event_id).with_for_update())
    if event is None: raise HTTPException(404, "Event not found")
    if event.max_team_size <= 1: raise HTTPException(409, "This event does not use teams")
    registration = db.scalar(select(EventRegistration).where(EventRegistration.user_id == user.user_id, EventRegistration.event_id == event.event_id))
    if registration is None or registration.status == "rejected":
        raise HTTPException(403, "Register for this event before joining a team")
    existing = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(Team_Info.user_id == user.user_id, Team.event_id == event.event_id))
    if existing:
        if existing.team_id == team.team_id: return existing
        raise HTTPException(409, "Already belongs to another team for this event")
    count = db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team.team_id)) or 0
    if count >= event.max_team_size: raise HTTPException(409, "Team is full")
    return TeamInfoRepository(db).create(TeamInfoCreate(team_id=team.team_id, user_id=user.user_id))
