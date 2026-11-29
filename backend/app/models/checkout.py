from datetime import datetime
from decimal import Decimal
from uuid import UUID
from sqlalchemy import String, Numeric, DateTime, ForeignKey, JSON, text, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class Checkout(Base):
    __tablename__ = "checkout_orders"

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    event_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    team_names: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", server_default=text("'pending'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("CURRENT_TIMESTAMP"))
