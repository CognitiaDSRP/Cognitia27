from sqlalchemy import select
from sqlalchemy.orm import Session
from uuid import UUID

from app.models.transaction import Transaction


class TransactionRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, *, user_id, amount, order_id: str, utr: str | None = None,
               payment_image_url: str | None = None, order_status: str = "awaiting_verification") -> Transaction:
        transaction = Transaction(user_id=user_id, amount=amount, order_id=order_id,
                                  utr=utr, payment_image_url=payment_image_url,
                                  order_status=order_status)

        self.db.add(transaction)
        self.db.flush()
        return transaction

    def get_by_id(self, transaction_id: int) -> Transaction | None:
        statement = select(Transaction).where(
            Transaction.transaction_id == transaction_id
        )
        return self.db.scalar(statement)

    def get_by_utr(self, utr: str) -> Transaction | None:
        statement = select(Transaction).where(
            Transaction.utr == utr
        )
        return self.db.scalar(statement)

    def get_by_order_id(self, order_id: str) -> Transaction | None:
        statement = select(Transaction).where(Transaction.order_id == order_id)
        return self.db.scalar(statement)

    def get_by_user(self, user_id: UUID) -> list[Transaction]:
        statement = select(Transaction).where(
            Transaction.user_id == user_id
        )
        return list(self.db.scalars(statement).all())

    def get_all(self) -> list[Transaction]:
        statement = select(Transaction)
        return list(self.db.scalars(statement).all())
