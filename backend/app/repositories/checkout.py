from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.checkout import Checkout


class CheckoutRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, checkout: Checkout) -> Checkout:
        self.db.add(checkout)
        self.db.flush()
        return checkout

    def get_locked(self, order_id: str) -> Checkout | None:
        return self.db.scalar(select(Checkout).where(Checkout.order_id == order_id).with_for_update())
