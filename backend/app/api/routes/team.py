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
from app.schemas.team import AdminTeamCreate, AdminTeamMemberAdd, TeamCreate, TeamJoin, TeamLeaderUpdate, TeamResponse, TeamUpdate
from app.schemas.team_info import TeamInfoCreate
from app.services.team import create_team, join_team, serialize_team
from app.repositories.team_info import TeamInfoRepository

router = APIRouter(prefix="/teams", tags=["Teams"])


def _audit_team(db: Session, actor: User, team: Team, action: str, changed_fields: list[str]) -> None:
    db.add(AdminAuditLog(actor_user_id=actor.user_id, target_type="team", target_id=str(team.team_id),
                         action=action, changed_fields=changed_fields))


@router.post("/", response_model=TeamResponse, status_code=201)
def create_team_route(data: TeamCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        team = create_team(db, user, data.event_id, data.name)
        db.commit()
        db.refresh(team)
        return serialize_team(db, team)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Team already exists or conflicts with membership") from exc
    except Exception:
        db.rollback()
        raise


@router.post("/admin", response_model=TeamResponse, status_code=201)
def admin_create_team(data: AdminTeamCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    attendee = db.get(User, data.leader_id)
    if attendee is None: raise HTTPException(404, "Team leader not found")
    if attendee.account_status != "active": raise HTTPException(409, "Inactive attendees cannot lead a team")
    try:
        event = db.scalar(select(Event).where(Event.event_id == data.event_id).with_for_update())
        if event is None: raise HTTPException(404, "Event not found")
        existing = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(
            Team_Info.user_id == attendee.user_id, Team.event_id == data.event_id))
        if existing: raise HTTPException(409, "Attendee already belongs to a team for this event")
        team = create_team(db, attendee, data.event_id, data.name)
        _audit_team(db, admin, team, "admin_team_created", ["event_id", "name", "leader_id"])
        db.commit()
        db.refresh(team)
        return serialize_team(db, team)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Team conflicts with existing team or membership data") from exc
    except Exception:
        db.rollback()
        raise


@router.post("/{team_id}/members", response_model=TeamResponse)
def admin_add_team_member(team_id: int, data: AdminTeamMemberAdd, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    event = db.scalar(select(Event).where(Event.event_id == team.event_id).with_for_update())
    if event is None: raise HTTPException(404, "Event not found")
    attendee = db.get(User, data.user_id)
    if attendee is None: raise HTTPException(404, "Attendee not found")
    if attendee.account_status != "active": raise HTTPException(409, "Inactive attendees cannot join a team")
    try:
        registration = db.scalar(select(EventRegistration).where(
            EventRegistration.event_id == team.event_id, EventRegistration.user_id == attendee.user_id))
        if registration is None or registration.status == "rejected":
            raise HTTPException(409, "Attendee must have a non-rejected registration for this event")
        membership = db.scalar(select(Team_Info).join(Team, Team.team_id == Team_Info.team_id).where(
            Team_Info.user_id == attendee.user_id, Team.event_id == team.event_id))
        if membership:
            raise HTTPException(409, "Attendee already belongs to a team for this event")
        count = db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team_id)) or 0
        if count >= event.max_team_size: raise HTTPException(409, "Team is full")
        TeamInfoRepository(db).create(TeamInfoCreate(team_id=team_id, user_id=attendee.user_id))
        _audit_team(db, admin, team, "admin_team_member_added", ["members"])
        db.commit()
        db.refresh(team)
        return serialize_team(db, team)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Membership conflicts with existing team data") from exc
    except Exception:
        db.rollback()
        raise


@router.post("/join", response_model=TeamResponse)
def join_team_route(data: TeamJoin, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        team = join_team(db, user, data.join_code)
        db.commit()
        return serialize_team(db, team)
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[TeamResponse])
def list_teams(event_id: int | None = Query(default=None, gt=0), limit: int = Query(20, ge=1, le=100),
               offset: int = Query(0, ge=0), db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    statement = select(Team).order_by(Team.team_id).limit(limit).offset(offset)
    if event_id is not None: statement = statement.where(Team.event_id == event_id)
    return [serialize_team(db, team) for team in db.scalars(statement).all()]


@router.get("/me", response_model=list[TeamResponse])
def leader_teams(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    teams = db.scalars(select(Team).where(Team.leader_id == user.user_id).order_by(Team.team_id)).all()
    return [serialize_team(db, team) for team in teams]


@router.get("/{team_id}", response_model=TeamResponse)
def get_team(team_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    is_member = db.scalar(select(Team_Info.user_id).where(Team_Info.team_id == team_id, Team_Info.user_id == user.user_id))
    if not is_member and user.role != "admin": raise HTTPException(403, "Team members or admins only")
    return serialize_team(db, team)


@router.patch("/{team_id}/leader", response_model=TeamResponse)
def transfer_leadership(team_id: int, data: TeamLeaderUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    if team.leader_id != user.user_id and user.role != "admin": raise HTTPException(403, "Team leader or admin required")
    member = db.scalar(select(Team_Info.user_id).where(Team_Info.team_id == team_id, Team_Info.user_id == data.leader_id))
    if member is None: raise HTTPException(400, "New leader must already be a team member")
    team.leader_id = data.leader_id
    if user.role == "admin": _audit_team(db, user, team, "admin_team_leader_transferred", ["leader_id"])
    db.commit()
    db.refresh(team)
    return serialize_team(db, team)


@router.delete("/{team_id}/members/{user_id}", status_code=204)
def remove_member(team_id: int, user_id: UUID, db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    is_leader = team.leader_id == current.user_id
    if current.user_id != user_id and not is_leader and current.role != "admin": raise HTTPException(403, "Self, team leader or admin required")
    member = db.scalar(select(Team_Info).where(Team_Info.team_id == team_id, Team_Info.user_id == user_id))
    if member is None: raise HTTPException(404, "Team member not found")
    count = db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team_id)) or 0
    if user_id == team.leader_id:
        if count > 1: raise HTTPException(400, "Transfer leadership before leaving the team")
        if current.role == "admin": _audit_team(db, current, team, "admin_team_deleted", [])
        db.delete(team)
    else:
        event = db.get(Event, team.event_id)
        if count - 1 < event.min_team_size: raise HTTPException(400, "Removal would put the team below its minimum size")
        if current.role == "admin": _audit_team(db, current, team, "admin_team_member_removed", ["members"])
        db.delete(member)
    db.commit()
    return Response(status_code=204)


@router.patch("/{team_id}", response_model=TeamResponse)
def rename_team(team_id: int, data: TeamUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    if team.leader_id != user.user_id and user.role != "admin": raise HTTPException(403, "Team leader or admin required")
    if data.name is not None:
        team.team_name = data.name.strip()
        if user.role == "admin": _audit_team(db, user, team, "admin_team_renamed", ["team_name"])
    db.commit()
    db.refresh(team)
    return serialize_team(db, team)


@router.delete("/{team_id}", status_code=204)
def delete_team(team_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    if team.leader_id != user.user_id and user.role != "admin": raise HTTPException(403, "Team leader or admin required")
    if user.role == "admin": _audit_team(db, user, team, "admin_team_deleted", [])
    db.delete(team)
    db.commit()
    return Response(status_code=204)
