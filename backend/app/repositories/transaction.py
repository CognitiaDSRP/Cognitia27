from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction
from app.schemas.transaction import TransactionCreate


class TransactionRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, transaction_data: TransactionCreate) -> Transaction:
        transaction = Transaction(
            **transaction_data.model_dump()
        )

        self.db.add(transaction)
        self.db.flush()
        return transaction

    def get_by_id(self, transaction_id: int) -> Transaction | None:
        statement = select(Transaction).where(
            Transaction.id == transaction_id
        )
        return self.db.scalar(statement)

    def get_by_utr(self, utr: str) -> Transaction | None:
        statement = select(Transaction).where(
            Transaction.utr == utr
        )
        return self.db.scalar(statement)

    def get_by_user(self, user_id: int) -> list[Transaction]:
        statement = select(Transaction).where(
            Transaction.user_id == user_id
        )
        return list(self.db.scalars(statement).all())

    def get_all(self) -> list[Transaction]:
        statement = select(Transaction)
        return list(self.db.scalars(statement).all())