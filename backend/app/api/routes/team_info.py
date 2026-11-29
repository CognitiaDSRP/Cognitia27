from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.auth import get_current_user
from app.db.database import get_db
from app.models.team_info import Team_Info
from app.models.user import User
from app.schemas.team import TeamJoin
from app.services.team import join_team

router = APIRouter(prefix="/team-members", tags=["Team Members"])


@router.post("/join", status_code=201)
def join_team_route(data: TeamJoin, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        member = join_team(db, user, data.join_code)
        db.commit()
        db.refresh(member)
        return {"team_info_id": member.team_info_id, "team_id": member.team_id, "user_id": str(member.user_id)}
    except Exception:
        db.rollback()
        raise
