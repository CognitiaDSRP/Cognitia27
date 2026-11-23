
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.repositories.event import EventRepository
from app.schemas.event import EventCreate, EventUpdate, EventResponse

router = APIRouter(prefix="/events", tags=["Events"])


@router.post("/", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(event_data: EventCreate, db: Session = Depends(get_db)):
    repo = EventRepository(db)
    try:
        event = repo.create(event_data)
        db.commit()
        db.refresh(event)
        return event
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Event conflicts with existing data")
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[EventResponse])
def get_all_events(db: Session = Depends(get_db)):
    return EventRepository(db).get_all()


@router.get("/{event_id}", response_model=EventResponse)
def get_event(event_id: int, db: Session = Depends(get_db)):
    event = EventRepository(db).get_by_id(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@router.patch("/{event_id}", response_model=EventResponse)
def update_event(event_id: int, event_data: EventUpdate, db: Session = Depends(get_db)):
    repo = EventRepository(db)
    event = repo.get_by_id(event_id)

    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    try:
        event = repo.update(event, event_data)
        db.commit()
        db.refresh(event)
        return event
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Event conflicts with existing data")
    except Exception:
        db.rollback()
        raise


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, db: Session = Depends(get_db)):
    repo = EventRepository(db)
    event = repo.get_by_id(event_id)

    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    try:
        repo.delete(event)
        db.commit()
    except Exception:
        db.rollback()
        raise
