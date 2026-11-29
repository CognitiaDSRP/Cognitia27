from sqlalchemy import select
from sqlalchemy.orm import Session
from uuid import UUID

from app.models.facility_availed import FacilityAvailed
from app.schemas.facility_availed import FacilityAvailedCreate


class FacilityAvailedRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        availed_data: FacilityAvailedCreate
    ) -> FacilityAvailed:

        availed = FacilityAvailed(**availed_data.model_dump())

        self.db.add(availed)
        self.db.flush()
        return availed

    def get_by_id(self, availed_id: int) -> FacilityAvailed | None:
        statement = select(FacilityAvailed).where(
            FacilityAvailed.id == availed_id
        )
        return self.db.scalar(statement)

    def get_by_user(self, user_id: UUID, *, limit: int = 20, offset: int = 0) -> list[FacilityAvailed]:
        statement = select(FacilityAvailed).where(
            FacilityAvailed.user_id == user_id
        ).order_by(FacilityAvailed.id).limit(limit).offset(offset)
        return list(self.db.scalars(statement).all())

    def get_by_facility(
        self,
        facility_id: int
    ) -> list[FacilityAvailed]:

        statement = select(FacilityAvailed).where(
            FacilityAvailed.facility_id == facility_id
        )

        return list(self.db.scalars(statement).all())

    def get_by_facility_and_user(
        self,
        facility_id: int,
        user_id: UUID
    ) -> FacilityAvailed | None:

        statement = select(FacilityAvailed).where(
            FacilityAvailed.facility_id == facility_id,
            FacilityAvailed.user_id == user_id
        )

        return self.db.scalar(statement)

    def delete(self, availed: FacilityAvailed) -> None:
        self.db.delete(availed)
        self.db.flush()

    def get_all(self, *, limit: int = 20, offset: int = 0) -> list[FacilityAvailed]:
        statement = select(FacilityAvailed).order_by(FacilityAvailed.id).limit(limit).offset(offset)
        return list(self.db.scalars(statement).all())
