
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.repositories.registration import RegistrationRepository
from app.schemas.registration import (
    EventRegistrationCreate,
    EventRegistrationResponse
)

router = APIRouter(
    prefix="/registrations",
    tags=["Event Registrations"]
)


@router.post(
    "/",
    response_model=EventRegistrationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_registration(
    registration_data: EventRegistrationCreate,
    db: Session = Depends(get_db)
):
    repo = RegistrationRepository(db)

    try:
        registration = repo.create(registration_data)
        db.commit()
        db.refresh(registration)
        return registration

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Registration already exists or referenced user/event is invalid"
        )

    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[EventRegistrationResponse])
def get_all_registrations(db: Session = Depends(get_db)):
    return RegistrationRepository(db).get_all()


@router.get(
    "/event/{event_id}/user/{user_id}",
    response_model=EventRegistrationResponse
)
def get_registration(
    event_id: int,
    user_id: int,
    db: Session = Depends(get_db)
):
    registration = RegistrationRepository(db).get_by_event_and_user(
        event_id,
        user_id
    )

    if not registration:
        raise HTTPException(status_code=404, detail="Registration not found")

    return registration


@router.delete(
    "/event/{event_id}/user/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_registration(
    event_id: int,
    user_id: int,
    db: Session = Depends(get_db)
):
    repo = RegistrationRepository(db)

    registration = repo.get_by_event_and_user(event_id, user_id)

    if not registration:
        raise HTTPException(status_code=404, detail="Registration not found")

    try:
        repo.delete(registration)
        db.commit()
    except Exception:
        db.rollback()
        raise
