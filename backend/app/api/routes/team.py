from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.auth import get_current_user
from app.db.database import get_db
from app.models.team import Team
from app.models.user import User
from app.schemas.team import TeamResponse, TeamUpdate

router = APIRouter(prefix="/teams", tags=["Teams"])


@router.get("/me", response_model=list[TeamResponse])
def leader_teams(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return list(db.scalars(select(Team).where(Team.leader_id == user.user_id)).all())


@router.patch("/{team_id}", response_model=TeamResponse)
def rename_team(team_id: int, data: TeamUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team = db.get(Team, team_id)
    if team is None: raise HTTPException(404, "Team not found")
    if team.leader_id != user.user_id: raise HTTPException(403, "Only the team leader can update this team")
    if data.team_name is not None: team.team_name = data.team_name.strip()
    db.commit()
    db.refresh(team)
    return team
