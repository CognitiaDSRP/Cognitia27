from sqlalchemy import select
from sqlalchemy.orm import Session
from uuid import UUID

from app.models.team_info import Team_Info
from app.schemas.team_info import TeamInfoCreate


class TeamInfoRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, member_data: TeamInfoCreate) -> Team_Info:
        member = Team_Info(**member_data.model_dump())
        self.db.add(member)
        self.db.flush()
        return member

    def get_by_id(self, member_id: int) -> Team_Info | None:
        statement = select(Team_Info).where(
            Team_Info.team_info_id == member_id
        )
        return self.db.scalar(statement)

    def get_by_team(self, team_id: int) -> list[Team_Info]:
        statement = select(Team_Info).where(
            Team_Info.team_id == team_id
        )
        return list(self.db.scalars(statement).all())

    def get_by_user(self, user_id: UUID) -> list[Team_Info]:
        statement = select(Team_Info).where(
            Team_Info.user_id == user_id
        )
        return list(self.db.scalars(statement).all())

    def get_by_team_and_user(
        self,
        team_id: int,
        user_id: UUID
    ) -> Team_Info | None:

        statement = select(Team_Info).where(
            Team_Info.team_id == team_id,
            Team_Info.user_id == user_id
        )

        return self.db.scalar(statement)

    def delete(self, member: Team_Info) -> None:
        self.db.delete(member)
        self.db.flush()

    def get_all(self) -> list[Team_Info]:
        statement = select(Team_Info)
        return list(self.db.scalars(statement).all())
