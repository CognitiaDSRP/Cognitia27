from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_admin
from app.db.database import get_db
from app.models.team import Team
from app.models.team_info import Team_Info
from app.models.user import User
from app.schemas.team import TeamJoin
from app.schemas.team_info import TeamInfoResponse
from app.services.team import join_team

router = APIRouter(prefix="/team-members", tags=["Team Members"])


@router.post("/join", status_code=200)
def legacy_join(data: TeamJoin, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        team = join_team(db, user, data.join_code)
        db.commit()
        return {"team_id": team.team_id, "event_id": team.event_id, "team_name": team.team_name}
    except Exception:
        db.rollback()
        raise


@router.get("/get_members_of_a_team/{team_id}", response_model=list[TeamInfoResponse])
def get_members_of_a_team(team_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    if db.get(Team, team_id) is None: raise HTTPException(404, "Team not found")
    return list(db.scalars(select(Team_Info).where(Team_Info.team_id == team_id).order_by(Team_Info.user_id)).all())


@router.get("/get_team_info_of_a_user/{user_id}", response_model=list[TeamInfoResponse])
def get_team_info_of_a_user(user_id: UUID, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                            db: Session = Depends(get_db), current: User = Depends(get_current_user)):
    if current.user_id != user_id and current.role != "admin": raise HTTPException(403, "Self or admin access required")
    return list(db.scalars(select(Team_Info).where(Team_Info.user_id == user_id).order_by(Team_Info.team_id).limit(limit).offset(offset)).all())


@router.get("/", response_model=list[TeamInfoResponse], include_in_schema=False, deprecated=True)
def get_all_team_info(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                      db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    return list(db.scalars(select(Team_Info).order_by(Team_Info.team_id, Team_Info.user_id).limit(limit).offset(offset)).all())
