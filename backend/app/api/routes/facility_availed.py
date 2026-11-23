
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.repositories.facility_availed import FacilityAvailedRepository
from app.schemas.facility_availed import FacilityAvailedCreate, FacilityAvailedResponse

router = APIRouter(prefix="/facility-availed", tags=["Facility Availed"])


@router.post("/", response_model=FacilityAvailedResponse, status_code=status.HTTP_201_CREATED)
def avail_facility(
    facility_data: FacilityAvailedCreate,
    db: Session = Depends(get_db)
):
    repo = FacilityAvailedRepository(db)

    try:
        record = repo.create(facility_data)
        db.commit()
        db.refresh(record)
        return record
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Facility availing record conflicts with existing data"
        )
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[FacilityAvailedResponse])
def get_all_facility_availed(db: Session = Depends(get_db)):
    return FacilityAvailedRepository(db).get_all()


@router.get("/{record_id}", response_model=FacilityAvailedResponse)
def get_facility_availed(record_id: int, db: Session = Depends(get_db)):
    record = FacilityAvailedRepository(db).get_by_id(record_id)

    if not record:
        raise HTTPException(status_code=404, detail="Facility availed record not found")

    return record


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_facility_availing(record_id: int, db: Session = Depends(get_db)):
    repo = FacilityAvailedRepository(db)
    record = repo.get_by_id(record_id)

    if not record:
        raise HTTPException(status_code=404, detail="Facility availed record not found")

    try:
        repo.delete(record)
        db.commit()
    except Exception:
        db.rollback()
        raise
