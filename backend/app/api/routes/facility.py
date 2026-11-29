
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db.database import get_db
from app.api.deps import require_admin
from app.repositories.facility import FacilityRepository
from app.schemas.facility import (
    FacilityCreate,
    FacilityUpdate,
    FacilityResponse
)


router = APIRouter(
    prefix="/facility",
    tags=["Facility"]
)


# CREATE FACILITY
@router.post(
    "/",
    response_model=FacilityResponse,
    status_code=status.HTTP_201_CREATED
)
def create_facility(
    facility_data: FacilityCreate,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
):
    repo = FacilityRepository(db)

    try:
        facility = repo.create(facility_data)

        db.commit()
        db.refresh(facility)

        return facility

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Facility conflicts with existing data"
        )

    except Exception:
        db.rollback()
        raise


# GET ALL FACILITIES
@router.get(
    "/",
    response_model=list[FacilityResponse]
)
def get_all_facilities(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    return FacilityRepository(db).get_all(limit=limit, offset=offset)


# GET FACILITY BY ID
@router.get(
    "/{facility_id}",
    response_model=FacilityResponse
)
def get_facility(
    facility_id: int,
    db: Session = Depends(get_db)
):
    facility = FacilityRepository(db).get_by_id(facility_id)

    if not facility:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found"
        )

    return facility


# UPDATE FACILITY
@router.patch(
    "/{facility_id}",
    response_model=FacilityResponse
)
def update_facility(
    facility_id: int,
    facility_data: FacilityUpdate,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
):
    repo = FacilityRepository(db)

    facility = repo.get_by_id(facility_id)

    if not facility:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found"
        )

    try:
        updated_facility = repo.update(facility, facility_data)

        db.commit()
        db.refresh(updated_facility)

        return updated_facility

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Facility update violates a database constraint"
        )

    except Exception:
        db.rollback()
        raise


# DELETE FACILITY
@router.delete(
    "/{facility_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
    deprecated=True,
)
def delete_facility(
    facility_id: int,
    db: Session = Depends(get_db),
    _admin=Depends(require_admin),
):
    repo = FacilityRepository(db)

    facility = repo.get_by_id(facility_id)

    if not facility:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facility not found"
        )

    try:
        repo.delete(facility)

        db.commit()

        return None

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete this facility because users have availed it"
        )

    except Exception:
        db.rollback()
        raise
