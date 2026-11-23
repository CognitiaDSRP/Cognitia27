
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.repositories.facility import FacilityRepository
from app.schemas.facility import FacilityCreate, FacilityUpdate, FacilityResponse

router = APIRouter(prefix="/facility", tags=["Facility"])


@router.post("/", response_model=FacilityResponse, status_code=status.HTTP_201_CREATED)
def create_facility(facility_data: FacilityCreate, db: Session = Depends(get_db)):
    repo = FacilityRepository(db)

    try:
        facility = repo.create(facility_data)
        db.commit()
        db.refresh(facility)
        return facility
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Facility conflicts with existing data")
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[FacilityResponse])
def get_all_facilities(db: Session = Depends(get_db)):
    return FacilityRepository(db).get_all()


@router.get("/{facility_id}", response_model=FacilityResponse)
def get_facility(facility_id: int, db: Session = Depends(get_db)):
    facility = FacilityRepository(db).get_by_id(facility_id)

    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    return facility


@router.patch("/{facility_id}", response_model=FacilityResponse)
def update_facility(
    facility_id: int,
    facility_data: FacilityUpdate,
    db: Session = Depends(get_db)
):
    repo = FacilityRepository(db)
    facility = repo.get_by_id(facility_id)

    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    try:
        facility = repo.update(facility, facility_data)
        db.commit()
        db.refresh(facility)
        return facility
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Facility conflicts with existing data")
    except Exception:
        db.rollback()
        raise


@router.delete("/{facility_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_facility(facility_id: int, db: Session = Depends(get_db)):
    repo = FacilityRepository(db)
    facility = repo.get_by_id(facility_id)

    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")

    try:
        repo.delete(facility)
        db.commit()
    except Exception:
        db.rollback()
        raise
