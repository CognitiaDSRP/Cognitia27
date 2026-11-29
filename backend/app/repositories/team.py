from sqlalchemy import select
from sqlalchemy.orm import Session
from secrets import token_hex
from uuid import UUID

from app.models.team import Team
from app.schemas.team import TeamCreate, TeamUpdate


class TeamRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_all(self) -> list[Team]:
        statement = select(Team)
        return list(self.db.scalars(statement).all())

    def create(self, team_data: TeamCreate) -> Team:
        team = Team(**team_data.model_dump(), join_code=token_hex(5).upper())
        self.db.add(team)
        self.db.flush()
        return team

    def get_by_id(self, team_id: int) -> Team | None:
        statement = select(Team).where(Team.team_id == team_id)
        return self.db.scalar(statement)

    def get_by_event(self, event_id: int) -> list[Team]:
        statement = select(Team).where(Team.event_id == event_id)
        return list(self.db.scalars(statement).all())

    def get_by_leader(self, leader_id: UUID) -> list[Team]:
        statement = select(Team).where(Team.leader_id == leader_id)
        return list(self.db.scalars(statement).all())

    def update(self, team: Team, team_data: TeamUpdate) -> Team:
        update_data = team_data.model_dump(exclude_unset=True)

        for key, value in update_data.items():
            setattr(team, key, value)

        self.db.flush()
        return team

    def delete(self, team: Team) -> None:
        self.db.delete(team)
        self.db.flush()
