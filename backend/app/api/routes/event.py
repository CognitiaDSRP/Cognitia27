
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.core.auth import require_admin
from app.repositories.event import EventRepository
from app.schemas.event import EventCreate, EventUpdate, EventResponse


router = APIRouter(
    prefix="/events",
    tags=["Events"]
)


# CREATE EVENT
@router.post(
    "/",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED
)
def create_event(
    event_data: EventCreate,
    db: Session = Depends(get_db),
    _admin = Depends(require_admin),
):
    repo = EventRepository(db)

    try:
        event = repo.create(event_data)

        db.commit()
        db.refresh(event)

        return event

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Event conflicts with existing data or violates a database constraint"
        )

    except Exception:
        db.rollback()
        raise


# GET ALL EVENTS
@router.get(
    "/",
    response_model=list[EventResponse]
)
def get_all_events(
    category: str | None = None,
    event_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    return EventRepository(db).get_all(category=category, status=event_status, limit=limit, offset=offset)


# GET EVENT BY ID
@router.get(
    "/{event_id}",
    response_model=EventResponse
)
def get_event(
    event_id: int,
    db: Session = Depends(get_db)
):
    event = EventRepository(db).get_by_id(event_id)

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )

    return event


# UPDATE EVENT
@router.patch(
    "/{event_id}",
    response_model=EventResponse
)
def update_event(
    event_id: int,
    event_data: EventUpdate,
    db: Session = Depends(get_db),
    _admin = Depends(require_admin),
):
    repo = EventRepository(db)

    event = repo.get_by_id(event_id)

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )

    try:
        updated_event = repo.update(event, event_data)

        db.commit()
        db.refresh(updated_event)

        return updated_event

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Event update violates a database constraint"
        )

    except Exception:
        db.rollback()
        raise


# DELETE EVENT
@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    _admin = Depends(require_admin),
):
    repo = EventRepository(db)

    event = repo.get_by_id(event_id)

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )

    try:
        repo.delete(event)

        db.commit()

        return None

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete this event because registrations or teams are associated with it"
        )

    except Exception:
        db.rollback()
        raise
