from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.facility_availed import FacilityAvailed
from app.models.user import User
from app.repositories.facility_availed import FacilityAvailedRepository
from app.schemas.facility_availed import FacilityAvailedCreate, FacilityAvailedResponse

router = APIRouter(prefix="/facility-availed", tags=["Facility Availed"])


@router.post("/", response_model=FacilityAvailedResponse, status_code=201)
def avail_facility(data: FacilityAvailedCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    target_user_id = data.user_id if user.role == "admin" and data.user_id is not None else user.user_id
    try:
        record = FacilityAvailedRepository(db).create(FacilityAvailedCreate(facility_id=data.facility_id, user_id=target_user_id))
        db.commit()
        db.refresh(record)
        return record
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Facility booking conflicts with an existing booking or invalid facility") from exc


@router.get("/", response_model=list[FacilityAvailedResponse])
def list_facility_availed(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                          db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    repo = FacilityAvailedRepository(db)
    if user.role == "admin": return repo.get_all(limit=limit, offset=offset)
    return repo.get_by_user(user.user_id, limit=limit, offset=offset)


@router.get("/{record_id}", response_model=FacilityAvailedResponse)
def get_facility_availed(record_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = FacilityAvailedRepository(db).get_by_id(record_id)
    if record is None: raise HTTPException(404, "Facility availed record not found")
    if record.user_id != user.user_id and user.role != "admin": raise HTTPException(403, "Booking owner or admin required")
    return record


@router.delete("/{record_id}", status_code=204)
def cancel_facility_availing(record_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    repo = FacilityAvailedRepository(db)
    record = repo.get_by_id(record_id)
    if record is None: raise HTTPException(404, "Facility availed record not found")
    if record.user_id != user.user_id and user.role != "admin": raise HTTPException(403, "Booking owner or admin required")
    repo.delete(record)
    db.commit()
    return Response(status_code=204)
