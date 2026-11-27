
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.repositories.team_info import TeamInfoRepository
from app.schemas.team_info import TeamInfoCreate, TeamInfoResponse

router = APIRouter(prefix="/team-members", tags=["Team Members"])


@router.post("/", response_model=TeamInfoResponse, status_code=status.HTTP_201_CREATED)
def add_team_member(member_data: TeamInfoCreate, db: Session = Depends(get_db)):
    repo = TeamInfoRepository(db)

    try:
        member = repo.create(member_data)
        db.commit()
        db.refresh(member)
        return member
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Member already belongs to this team or referenced data is invalid"
        )
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[TeamInfoResponse])
def get_all_team_members(db: Session = Depends(get_db)):
    return TeamInfoRepository(db).get_all()


@router.get("/{member_id}", response_model=TeamInfoResponse)
def get_team_member(member_id: int, db: Session = Depends(get_db)):
    member = TeamInfoRepository(db).get_by_id(member_id)

    if not member:
        raise HTTPException(status_code=404, detail="Team member record not found")

    return member

@router.get("/get_members_of_a_team/{team_id}", response_model=list[TeamInfoResponse])
def get_team_member(team_id: int, db: Session = Depends(get_db)):
    team_info = TeamInfoRepository(db).get_by_team(team_id)

    if not team_info:
        raise HTTPException(status_code=404, detail="Team info for this team_id not found")

    return team_info


@router.get("/get_team_info_of_a_user/{user_id}", response_model=list[TeamInfoResponse])
def get_team_info_of_a_user(user_id: int, db: Session = Depends(get_db)):
    team_info = TeamInfoRepository(db).get_by_user(user_id)

    if not team_info:
        raise HTTPException(status_code=404, detail="Teams for this user not found")

    return team_info


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_team_member(member_id: int, db: Session = Depends(get_db)):
    repo = TeamInfoRepository(db)
    member = repo.get_by_id(member_id)

    if not member:
        raise HTTPException(status_code=404, detail="Team member record not found")

    try:
        repo.delete(member)
        db.commit()
    except Exception:
        db.rollback()
        raise
