from datetime import datetime, timezone
from decimal import Decimal
from secrets import token_urlsafe
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.checkout import Checkout
from app.models.event import Event
from app.models.registration import EventRegistration
from app.models.team import Team
from app.models.team_info import Team_Info
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.checkout import CheckoutRepository
from app.repositories.registration import RegistrationRepository
from app.repositories.team import TeamRepository
from app.repositories.team_info import TeamInfoRepository
from app.repositories.transaction import TransactionRepository
from app.schemas.registration import EventRegistrationCreate
from app.schemas.team import TeamCreate
from app.schemas.team_info import TeamInfoCreate
from app.services.google_payment_mirror import try_mirror_payment


def _available(event: Event, now: datetime) -> bool:
    if event.status != "published" or not event.registration_start_date or not event.registration_end_date:
        return False
    start, end = event.registration_start_date, event.registration_end_date
    if start.tzinfo is None: start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None: end = end.replace(tzinfo=timezone.utc)
    return start <= now < end


def initiate_checkout(db: Session, user: User, event_ids: list[int], team_names: dict[int, str]) -> dict:
    if not user.phone or not user.school_name:
        raise HTTPException(400, "Complete your profile before checkout")
    if len(set(event_ids)) != len(event_ids): raise HTTPException(422, "Duplicate events are not allowed")
    now = datetime.now(timezone.utc)
    events = list(db.scalars(select(Event).where(Event.event_id.in_(event_ids)).order_by(Event.event_id)).all())
    if len(events) != len(event_ids): raise HTTPException(404, "One or more events do not exist")
    for event in events:
        if not _available(event, now): raise HTTPException(409, f"Registration is not open for {event.name}")
        if db.scalar(select(EventRegistration.registration_id).where(EventRegistration.event_id == event.event_id, EventRegistration.user_id == user.user_id)):
            raise HTTPException(409, f"Already registered for {event.name}")
    amount = sum((event.fees for event in events), Decimal("0.00"))
    if amount <= 0: raise HTTPException(422, "Checkout total must be greater than zero")
    order_id = "CAT-" + token_urlsafe(18).replace("-", "").replace("_", "")
    checkout = Checkout(order_id=order_id, user_id=user.user_id, event_ids=event_ids,
                        team_names={str(k): v for k, v in team_names.items()}, amount=amount)
    CheckoutRepository(db).create(checkout)
    db.commit()
    return {"order_id": order_id, "amount": amount,
            "user": {"first_name": user.first_name, "last_name": user.last_name, "email": user.email, "phone": user.phone},
            "events": [{"event_id": e.event_id, "name": e.name, "category": e.category, "fee": e.fees} for e in events],
            "form_url": settings.PAYMENT_FORM_URL}


def submit_payment(db: Session, user: User, order_id: str, amount: Decimal, utr: str, image_url: str) -> Transaction:
    checkout = CheckoutRepository(db).get_locked(order_id)
    if not checkout or checkout.user_id != user.user_id: raise HTTPException(404, "Checkout not found")
    prior = db.scalar(select(Transaction).where(Transaction.order_id == order_id))
    if prior:
        if prior.user_id == user.user_id and prior.utr == utr and prior.amount == amount: return prior
        raise HTTPException(409, "Order has already been submitted")
    if checkout.status != "pending": raise HTTPException(409, "Order has already been processed")
    if amount != checkout.amount: raise HTTPException(422, "Submitted amount does not match checkout amount")
    if db.scalar(select(Transaction.transaction_id).where(Transaction.utr == utr)): raise HTTPException(409, "UTR has already been used")
    events = list(db.scalars(select(Event).where(Event.event_id.in_(checkout.event_ids)).order_by(Event.event_id).with_for_update()).all())
    if len(events) != len(checkout.event_ids): raise HTTPException(409, "Checkout event set is no longer valid")
    now = datetime.now(timezone.utc)
    for event in events:
        if not _available(event, now): raise HTTPException(409, f"Registration is no longer open for {event.name}")
        if db.scalar(select(EventRegistration.registration_id).where(EventRegistration.event_id == event.event_id, EventRegistration.user_id == user.user_id)):
            raise HTTPException(409, f"Already registered for {event.name}")
    transaction = TransactionRepository(db).create(user_id=user.user_id, amount=checkout.amount, utr=utr,
        payment_image_url=image_url, order_id=order_id, order_status="awaiting_verification")
    for event in events:
        registration = RegistrationRepository(db).create(EventRegistrationCreate(event_id=event.event_id, user_id=user.user_id))
        registration.status = "awaiting_verification"
        if event.max_team_size > 1:
            team_name = checkout.team_names.get(str(event.event_id)) or f"{user.first_name} {user.last_name}'s Team".strip()
            team = TeamRepository(db).create(TeamCreate(event_id=event.event_id, name=team_name), leader_id=user.user_id)
            TeamInfoRepository(db).create(TeamInfoCreate(team_id=team.team_id, user_id=user.user_id))
    checkout.status = "submitted"
    db.commit()
    db.refresh(transaction)
    try_mirror_payment(transaction, user)
    return transaction


def verify_payment(db: Session, transaction: Transaction, status: str, *, reviewer_id: UUID | None = None,
                   review_reason: str | None = None) -> Transaction:
    if transaction.order_status == status:
        return transaction
    if transaction.order_status not in {"awaiting_verification", "pending"}:
        raise HTTPException(409, "Payment has already been reviewed")
    checkout = db.get(Checkout, transaction.order_id)
    if checkout is None: raise HTTPException(409, "Checkout data is unavailable")
    if status == "verified":
        events = list(db.scalars(select(Event).where(Event.event_id.in_(checkout.event_ids))).all())
        registrations = list(db.scalars(select(EventRegistration).where(
            EventRegistration.user_id == transaction.user_id,
            EventRegistration.event_id.in_(checkout.event_ids))).all())
        if len(registrations) != len(checkout.event_ids) or any(r.status == "rejected" for r in registrations):
            raise HTTPException(409, "Checkout registrations are incomplete or rejected")
        for event in events:
            if event.max_team_size > 1:
                team = db.scalar(select(Team).join(Team_Info, Team_Info.team_id == Team.team_id).where(
                    Team.event_id == event.event_id, Team_Info.user_id == transaction.user_id))
                count = db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team.team_id)) if team else 0
                if (count or 0) < event.min_team_size:
                    raise HTTPException(409, f"Team for {event.name} has not reached its minimum size")
    transaction.order_status = status
    transaction.reviewed_by = reviewer_id
    transaction.reviewed_at = datetime.now(timezone.utc)
    transaction.review_reason = review_reason
    db.query(EventRegistration).filter(EventRegistration.user_id == transaction.user_id,
       EventRegistration.event_id.in_(checkout.event_ids)).update({EventRegistration.status: status}, synchronize_session=False)
    checkout.status = status
    db.commit()
    db.refresh(transaction)
    return transaction
