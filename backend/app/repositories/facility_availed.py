from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.facilities_availed import Facilities_Availed
from app.schemas.facility_availed import FacilitiesAvailedCreate


class FacilitiesAvailedRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        availed_data: FacilitiesAvailedCreate
    ) -> Facilities_Availed:

        availed = Facilities_Availed(**availed_data.model_dump())

        self.db.add(availed)
        self.db.flush()
        return availed

    def get_by_id(self, availed_id: int) -> Facilities_Availed | None:
        statement = select(Facilities_Availed).where(
            Facilities_Availed.id == availed_id
        )
        return self.db.scalar(statement)

    def get_by_user(self, user_id: int) -> list[Facilities_Availed]:
        statement = select(Facilities_Availed).where(
            Facilities_Availed.user_id == user_id
        )
        return list(self.db.scalars(statement).all())

    def get_by_facility(
        self,
        facility_id: int
    ) -> list[Facilities_Availed]:

        statement = select(Facilities_Availed).where(
            Facilities_Availed.facility_id == facility_id
        )

        return list(self.db.scalars(statement).all())

    def get_by_facility_and_user(
        self,
        facility_id: int,
        user_id: int
    ) -> Facilities_Availed | None:

        statement = select(Facilities_Availed).where(
            Facilities_Availed.facility_id == facility_id,
            Facilities_Availed.user_id == user_id
        )

        return self.db.scalar(statement)

    def delete(self, availed: Facilities_Availed) -> None:
        self.db.delete(availed)
        self.db.flush()