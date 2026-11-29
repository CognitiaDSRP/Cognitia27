from datetime import datetime
from decimal import Decimal
from uuid import UUID
from sqlalchemy import Integer, String, Numeric, DateTime, ForeignKey, CheckConstraint, text, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class Transaction(Base):
    __tablename__ = "transaction_logs"
    __table_args__ = (
        CheckConstraint("amount > 0", name="check_transaction_amount"),
        CheckConstraint("order_status IN ('pending', 'awaiting_verification', 'verified', 'rejected')", name="check_transaction_status"),
    )

    transaction_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    utr: Mapped[str | None] = mapped_column(String(100), unique=True)
    payment_image_url: Mapped[str | None] = mapped_column(String(1000))
    order_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    order_status: Mapped[str] = mapped_column(String(32), nullable=False, default="awaiting_verification", server_default=text("'awaiting_verification'"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
