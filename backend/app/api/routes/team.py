from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_admin
from app.db.database import get_db
from app.models.event import Event
from app.models.team import Team
from app.models.team_info import Team_Info
from app.models.user import User
from app.repositories.team import TeamRepository
from app.schemas.team import TeamCreate, TeamJoin, TeamLeaderUpdate, TeamResponse, TeamUpdate
from app.services.team import create_team, join_team, serialize_team

router = APIRouter(prefix="/teams", tags=["Teams"])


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
        db.delete(team)
    else:
        event = db.get(Event, team.event_id)
        if count - 1 < event.min_team_size: raise HTTPException(400, "Removal would put the team below its minimum size")
        db.delete(member)
    db.commit()
    return Response(status_code=204)


@router.patch("/{team_id}", response_model=TeamResponse)
def rename_team(team_id: int, data: TeamUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    if team.leader_id != user.user_id and user.role != "admin": raise HTTPException(403, "Team leader or admin required")
    if data.name is not None: team.team_name = data.name.strip()
    db.commit()
    db.refresh(team)
    return serialize_team(db, team)


@router.delete("/{team_id}", status_code=204)
def delete_team(team_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    if team.leader_id != user.user_id and user.role != "admin": raise HTTPException(403, "Team leader or admin required")
    db.delete(team)
    db.commit()
    return Response(status_code=204)
