from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.facility import Facility
from app.schemas.facility import FacilityCreate, FacilityUpdate


class FacilityRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, facility_data: FacilityCreate) -> Facility:
        facility = Facility(**facility_data.model_dump())
        self.db.add(facility)
        self.db.flush()
        return facility

    def get_by_id(self, facility_id: int) -> Facility | None:
        statement = select(Facility).where(
            Facility.id == facility_id
        )
        return self.db.scalar(statement)

    def get_all(self, *, limit: int = 20, offset: int = 0) -> list[Facility]:
        statement = select(Facility).order_by(Facility.id).limit(limit).offset(offset)
        return list(self.db.scalars(statement).all())

    def update(
        self,
        facility: Facility,
        facility_data: FacilityUpdate
    ) -> Facility:

        update_data = facility_data.model_dump(exclude_unset=True)

        for key, value in update_data.items():
            setattr(facility, key, value)

        self.db.flush()
        return facility

    def delete(self, facility: Facility) -> None:
        self.db.delete(facility)
        self.db.flush()
