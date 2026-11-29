from sqlalchemy import select
from sqlalchemy.orm import Session
from secrets import choice
from uuid import UUID
from sqlalchemy.exc import IntegrityError

from app.models.team import Team
from app.schemas.team import TeamCreate, TeamUpdate


class TeamRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_all(self) -> list[Team]:
        statement = select(Team)
        return list(self.db.scalars(statement).all())

    def create(self, team_data: TeamCreate, *, leader_id: UUID) -> Team:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        for _ in range(10):
            code = "".join(choice(alphabet) for _ in range(7))
            if self.db.scalar(select(Team.team_id).where(Team.join_code == code)) is None:
                team = Team(event_id=team_data.event_id, leader_id=leader_id,
                            team_name=team_data.name.strip(), join_code=code)
                try:
                    with self.db.begin_nested():
                        self.db.add(team)
                        self.db.flush()
                    return team
                except IntegrityError:
                    if self.db.scalar(select(Team.team_id).where(Team.join_code == code)) is not None:
                        continue
                    raise
        raise RuntimeError("Unable to allocate a unique team join code")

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
        if "name" in update_data and update_data["name"] is not None:
            team.team_name = update_data["name"].strip()

        self.db.flush()
        return team

    def delete(self, team: Team) -> None:
        self.db.delete(team)
        self.db.flush()
