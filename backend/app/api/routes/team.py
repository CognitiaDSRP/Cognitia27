
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.repositories.team import TeamRepository
from app.schemas.team import TeamCreate, TeamUpdate, TeamResponse


router = APIRouter(
    prefix="/teams",
    tags=["Teams"]
)


# CREATE TEAM
@router.post(
    "/",
    response_model=TeamResponse,
    status_code=status.HTTP_201_CREATED
)
def create_team(
    team_data: TeamCreate,
    db: Session = Depends(get_db)
):
    repo = TeamRepository(db)

    try:
        team = repo.create(team_data)

        db.commit()
        db.refresh(team)

        return team

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Team conflicts with existing data or referenced event/user is invalid"
        )

    except Exception:
        db.rollback()
        raise


# GET ALL TEAMS
@router.get(
    "/",
    response_model=list[TeamResponse]
)
def get_all_teams(
    db: Session = Depends(get_db)
):
    return TeamRepository(db).get_all()


# GET TEAM BY ID
@router.get(
    "/{team_id}",
    response_model=TeamResponse
)
def get_team(
    team_id: int,
    db: Session = Depends(get_db)
):
    team = TeamRepository(db).get_by_id(team_id)

    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    return team


# UPDATE TEAM
@router.patch(
    "/{team_id}",
    response_model=TeamResponse
)
def update_team(
    team_id: int,
    team_data: TeamUpdate,
    db: Session = Depends(get_db)
):
    repo = TeamRepository(db)

    team = repo.get_by_id(team_id)

    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    try:
        updated_team = repo.update(team, team_data)

        db.commit()
        db.refresh(updated_team)

        return updated_team

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Team update violates a database constraint"
        )

    except Exception:
        db.rollback()
        raise


# DELETE TEAM
@router.delete(
    "/{team_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_team(
    team_id: int,
    db: Session = Depends(get_db)
):
    repo = TeamRepository(db)

    team = repo.get_by_id(team_id)

    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    try:
        repo.delete(team)

        db.commit()

        return None

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete this team because team members are associated with it"
        )

    except Exception:
        db.rollback()
        raise
