from datetime import datetime, timezone
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import cast, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import JSONB
from app.api.deps import get_current_user, require_admin, verify_service_api_key
from app.db.database import get_db
from app.models.checkout import Checkout
from app.models.transaction import Transaction
from app.models.user import User
from app.models.admin_audit import AdminAuditLog
from app.models.registration import EventRegistration
from app.schemas.transaction import (AppsScriptOrderUpdate, CheckoutCreate, CheckoutResponse,
    PaymentSubmission, TransactionResponse, TransactionStatusUpdate, VerifyPayment)
from app.services.transaction import initiate_checkout, submit_payment, verify_payment

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.post("/checkout", response_model=CheckoutResponse, status_code=201)
def create_checkout(data: CheckoutCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return initiate_checkout(db, user, data.event_ids, data.team_names)


@router.post("/submit", response_model=TransactionResponse, status_code=201)
@router.post("/", response_model=TransactionResponse, status_code=201)
def submit_checkout(data: PaymentSubmission, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        return submit_payment(db, user, data.order_id, data.amount, data.utr.strip(), str(data.payment_image_url))
    except Exception:
        db.rollback()
        raise


@router.post("/external-submit", response_model=TransactionResponse, status_code=201)
def external_form_submission(data: PaymentSubmission, db: Session = Depends(get_db), _service=Depends(verify_service_api_key)):
    checkout = db.get(Checkout, data.order_id)
    if checkout is None: raise HTTPException(404, "Checkout not found")
    owner = db.get(User, checkout.user_id)
    if owner is None: raise HTTPException(409, "Checkout user is unavailable")
    try:
        return submit_payment(db, owner, data.order_id, data.amount, data.utr.strip(), str(data.payment_image_url))
    except Exception:
        db.rollback()
        raise


@router.get("/service/pending", response_model=list[TransactionResponse])
def service_pending(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                    db: Session = Depends(get_db), _service=Depends(verify_service_api_key)):
    return list(db.scalars(select(Transaction).where(Transaction.order_status.in_(["pending", "awaiting_verification"]))
                           .order_by(Transaction.timestamp).limit(limit).offset(offset)).all())


@router.patch("/service/{transaction_id}", response_model=TransactionResponse)
def service_update(transaction_id: int, data: AppsScriptOrderUpdate, db: Session = Depends(get_db),
                   _service=Depends(verify_service_api_key)):
    transaction = db.scalar(select(Transaction).where(Transaction.transaction_id == transaction_id).with_for_update())
    if transaction is None: raise HTTPException(404, "Transaction not found")
    duplicate = db.scalar(select(Transaction.transaction_id).where(Transaction.order_id == data.order_id, Transaction.transaction_id != transaction_id))
    if duplicate: raise HTTPException(409, "Order ID is already assigned to another transaction")
    checkout = db.get(Checkout, transaction.order_id)
    try:
        if transaction.order_status not in ("pending", "awaiting_verification"):
            raise HTTPException(409, "Only pending payments can be updated by the service")
        transaction.order_id = data.order_id
        if checkout:
            checkout.order_id = data.order_id
            checkout.status = "submitted" if data.order_status in ("pending", "awaiting_verification") else data.order_status
        if data.order_status == "pending":
            transaction.order_status = "pending"
            if checkout:
                db.query(EventRegistration).filter(EventRegistration.user_id == transaction.user_id,
                    EventRegistration.event_id.in_(checkout.event_ids)).update({EventRegistration.status: "awaiting_verification"}, synchronize_session=False)
                checkout.status = "submitted"
            db.commit()
        elif checkout:
            db.flush()
            verify_payment(db, transaction, data.order_status)
        else:
            transaction.order_status = data.order_status
            db.commit()
        db.refresh(transaction)
        return transaction
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Order update conflicts with existing data") from exc
    except Exception:
        db.rollback()
        raise


@router.get("/", response_model=list[TransactionResponse])
def list_transactions(order_status: str | None = Query(default=None, pattern="^(pending|awaiting_verification|verified|rejected)$"), limit: int = Query(20, ge=1, le=100),
                      offset: int = Query(0, ge=0), user_id: UUID | None = None,
                      event_id: int | None = Query(default=None, gt=0), search: str | None = Query(default=None, max_length=200),
                      submitted_after: datetime | None = None, submitted_before: datetime | None = None,
                      db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    statement = select(Transaction).order_by(Transaction.timestamp.desc()).limit(limit).offset(offset)
    if user.role != "admin": statement = statement.where(Transaction.user_id == user.user_id)
    if order_status is not None: statement = statement.where(Transaction.order_status == order_status)
    if user_id is not None:
        if user.role != "admin" and user_id != user.user_id: raise HTTPException(403, "Admin access required to filter another attendee")
        statement = statement.where(Transaction.user_id == user_id)
    if event_id is not None:
        checkout_orders = select(Checkout.order_id).where(cast(Checkout.event_ids, JSONB).contains([event_id]))
        statement = statement.where(Transaction.order_id.in_(checkout_orders))
    if search:
        pattern = f"%{search.strip()}%"
        matching_attendees = select(User.user_id).where(or_(User.email.ilike(pattern), User.first_name.ilike(pattern),
            User.last_name.ilike(pattern), User.university_id.ilike(pattern)))
        statement = statement.where(or_(Transaction.order_id.ilike(pattern), Transaction.utr.ilike(pattern),
                                        Transaction.user_id.in_(matching_attendees)))
    if submitted_after is not None: statement = statement.where(Transaction.timestamp >= submitted_after)
    if submitted_before is not None: statement = statement.where(Transaction.timestamp <= submitted_before)
    if submitted_after is not None and submitted_before is not None and submitted_after > submitted_before:
        raise HTTPException(422, "submitted_after must be earlier than submitted_before")
    return list(db.scalars(statement).all())


@router.get("/me", response_model=list[TransactionResponse])
def my_transactions(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return list(db.scalars(select(Transaction).where(Transaction.user_id == user.user_id).order_by(Transaction.timestamp.desc())).all())


@router.get("/{transaction_id}", response_model=TransactionResponse)
def get_transaction(transaction_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    transaction = db.get(Transaction, transaction_id)
    if transaction is None: raise HTTPException(404, "Transaction not found")
    if transaction.user_id != user.user_id and user.role != "admin": raise HTTPException(403, "Transaction owner or admin required")
    return transaction


@router.patch("/{transaction_id}/status", response_model=TransactionResponse)
def update_transaction_status(transaction_id: int, data: TransactionStatusUpdate,
                              db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    transaction = db.scalar(select(Transaction).where(Transaction.transaction_id == transaction_id).with_for_update())
    if transaction is None: raise HTTPException(404, "Transaction not found")
    if transaction.order_status == data.order_status:
        return transaction
    if data.order_status == "pending":
        if transaction.order_status not in ("pending", "awaiting_verification"):
            raise HTTPException(409, "Only pending payments can return to pending")
        transaction.order_status = "pending"
        checkout = db.get(Checkout, transaction.order_id)
        if checkout:
            db.query(EventRegistration).filter(EventRegistration.user_id == transaction.user_id,
                EventRegistration.event_id.in_(checkout.event_ids)).update({EventRegistration.status: "awaiting_verification"}, synchronize_session=False)
            checkout.status = "submitted"
        db.add(AdminAuditLog(actor_user_id=admin.user_id, target_type="transaction", target_id=str(transaction.transaction_id),
                             action="admin_payment_returned_to_pending", changed_fields=["order_status"]))
        db.commit()
        db.refresh(transaction)
        return transaction
    try:
        transaction.reviewed_by = admin.user_id
        transaction.reviewed_at = datetime.now(timezone.utc)
        transaction.review_reason = data.review_reason
        db.add(AdminAuditLog(actor_user_id=admin.user_id, target_type="transaction", target_id=str(transaction.transaction_id),
                             action=f"admin_payment_{data.order_status}", changed_fields=["order_status", "review_reason", "reviewed_by", "reviewed_at"]))
        checkout = db.get(Checkout, transaction.order_id)
        if checkout is None:
            transaction.order_status = data.order_status
            db.commit()
            db.refresh(transaction)
            return transaction
        return verify_payment(db, transaction, data.order_status, reviewer_id=admin.user_id,
                              review_reason=data.review_reason)
    except Exception:
        db.rollback()
        raise


@router.patch("/orders/{order_id}/verify", response_model=TransactionResponse, include_in_schema=False, deprecated=True)
def legacy_review_payment(order_id: str, data: VerifyPayment, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    transaction = db.scalar(select(Transaction).where(Transaction.order_id == order_id).with_for_update())
    if transaction is None: raise HTTPException(404, "Transaction not found")
    if data.order_status == "pending":
        transaction.order_status = "pending"
        db.commit()
        return transaction
    checkout = db.get(Checkout, transaction.order_id)
    if checkout is None:
        transaction.order_status = data.order_status
        db.commit()
        return transaction
    return verify_payment(db, transaction, data.order_status)
