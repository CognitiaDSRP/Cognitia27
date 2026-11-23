
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.repositories.team import TeamRepository
from app.schemas.team import TeamCreate, TeamUpdate, TeamResponse

router = APIRouter(prefix="/teams", tags=["Teams"])


@router.post("/", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
def create_team(team_data: TeamCreate, db: Session = Depends(get_db)):
    repo = TeamRepository(db)

    try:
        team = repo.create(team_data)
        db.commit()
        db.refresh(team)
        return team
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Team conflicts with existing data")
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[TeamResponse])
def get_all_teams(db: Session = Depends(get_db)):
    return TeamRepository(db).get_all()


@router.get("/{team_id}", response_model=TeamResponse)
def get_team(team_id: int, db: Session = Depends(get_db)):
    team = TeamRepository(db).get_by_id(team_id)

    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    return team


@router.patch("/{team_id}", response_model=TeamResponse)
def update_team(team_id: int, team_data: TeamUpdate, db: Session = Depends(get_db)):
    repo = TeamRepository(db)
    team = repo.get_by_id(team_id)

    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    try:
        team = repo.update(team, team_data)
        db.commit()
        db.refresh(team)
        return team
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Team conflicts with existing data")
    except Exception:
        db.rollback()
        raise


@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team(team_id: int, db: Session = Depends(get_db)):
    repo = TeamRepository(db)
    team = repo.get_by_id(team_id)

    if not team:
        raise HTTPException(status_code=404, detail="Team not found")

    try:
        repo.delete(team)
        db.commit()
    except Exception:
        db.rollback()
        raise
