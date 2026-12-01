"""SQLite-backed workflow checks for the admin API without a Supabase instance."""
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite:///unused-admin-runtime-test.db")

from fastapi import HTTPException
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models import AdminAuditLog, Checkout, Event, EventAttendance, EventRegistration, Team, Team_Info, Transaction, User
from app.api.routes.admin import admin_overview
from app.main import admin_dashboard_page, app
from app.api.routes.attendance import attendance_summary, check_in, undo_check_in
from app.api.routes.registration import admin_create_registration, create_on_spot_registration, delete_registration
from app.api.routes.team import admin_add_team_member, admin_create_team
from app.api.routes.transaction import update_transaction_status
from app.api.routes.user import update_user_status
from app.schemas.attendance import AttendanceCheckIn, AttendanceUndo
from app.schemas.onsite import OnSpotRegistrationCreate
from app.schemas.team import AdminTeamCreate, AdminTeamMemberAdd
from app.schemas.transaction import TransactionStatusUpdate
from app.schemas.registration import AdminRegistrationCreate
from app.schemas.user import UserStatusUpdate


class AdminRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)
        self.admin = User(user_id=uuid4(), uid="admin-google", first_name="Admin", last_name="User",
                          email="admin@example.com", role="admin", account_status="active")
        self.attendee = User(user_id=uuid4(), uid="attendee-google", first_name="Ada", last_name="Attendee",
                             email="ada@example.com", phone="1234567890", school_name="Example College",
                             university_id="CAT-001", role="user", account_status="active")
        self.other = User(user_id=uuid4(), uid="other-google", first_name="Grace", last_name="Member",
                          email="grace@example.com", phone="1234567891", school_name="Example College",
                          role="user", account_status="active")
        self.db.add_all([self.admin, self.attendee, self.other])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def make_event(self, *, name="Runtime Event", fees=Decimal("0.00"), max_team_size=1, min_team_size=1):
        now = datetime.now(timezone.utc)
        event = Event(name=name, category="testing", venue="Main Hall", status="published",
            start_time=now - timedelta(minutes=30), end_time=now + timedelta(hours=2),
            registration_start_date=now - timedelta(days=1), registration_end_date=now + timedelta(days=1),
            min_team_size=min_team_size, max_team_size=max_team_size, fees=fees)
        self.db.add(event)
        self.db.commit()
        return event

    def test_dashboard_route_and_openapi_are_available(self):
        page = admin_dashboard_page()
        self.assertTrue(Path(page.path).is_file())
        paths = app.openapi()["paths"]
        self.assertIn("/auth/config", paths)
        self.assertIn("/admin/overview", paths)

    def test_on_spot_payment_attendance_undo_and_overview(self):
        event = self.make_event(fees=Decimal("250.00"))
        result = create_on_spot_registration(OnSpotRegistrationCreate(event_id=event.event_id,
            user_id=self.attendee.user_id, payment_method="cash"), self.db, self.admin)
        self.assertEqual(result["registration"].source, "onsite")
        self.assertEqual(result["registration"].status, "verified")
        self.assertEqual(result["amount_collected"], Decimal("250.00"))
        transaction = self.db.get(Transaction, result["transaction_id"])
        checkout = self.db.get(Checkout, result["order_id"])
        self.assertEqual(transaction.order_status, "verified")
        self.assertEqual(transaction.payment_method, "cash")
        self.assertEqual(checkout.status, "verified")

        first_checkin = check_in(event.event_id, AttendanceCheckIn(registration_id=result["registration"].registration_id), self.db, self.admin)
        self.assertTrue(first_checkin["checked_in"])
        with self.assertRaises(HTTPException) as duplicate:
            check_in(event.event_id, AttendanceCheckIn(registration_id=result["registration"].registration_id), self.db, self.admin)
        self.assertEqual(duplicate.exception.status_code, 409)

        attendance = self.db.scalar(select(EventAttendance).where(EventAttendance.registration_id == result["registration"].registration_id))
        undone = undo_check_in(attendance.attendance_id, AttendanceUndo(reason="Wrong attendee scanned"), self.db, self.admin)
        self.assertFalse(undone["checked_in"])
        rechecked = check_in(event.event_id, AttendanceCheckIn(registration_id=result["registration"].registration_id), self.db, self.admin)
        self.assertTrue(rechecked["checked_in"])
        summary = attendance_summary(event.event_id, self.db, self.admin)
        self.assertEqual((summary["registered"], summary["checked_in"], summary["not_checked_in"]), (1, 1, 0))

        overview = admin_overview(None, None, None, self.db, self.admin)
        self.assertEqual(overview["registrations"]["total"], 1)
        self.assertEqual(overview["attendance"]["checked_in"], 1)
        self.assertEqual(overview["payments"]["pending_review_count"], 0)
        self.assertGreaterEqual(self.db.scalar(select(func.count()).select_from(AdminAuditLog)), 4)
        with self.assertRaises(HTTPException) as protected_delete:
            delete_registration(result["registration"].registration_id, self.db, self.admin)
        self.assertEqual(protected_delete.exception.status_code, 409)

    def test_team_admin_add_member_enforces_registration_and_capacity(self):
        event = self.make_event(name="Team Event", max_team_size=2, min_team_size=1)
        for attendee in (self.attendee, self.other):
            self.db.add(EventRegistration(event_id=event.event_id, user_id=attendee.user_id, status="verified"))
        self.db.commit()
        team = admin_create_team(AdminTeamCreate(event_id=event.event_id, name="Operators", leader_id=self.attendee.user_id), self.db, self.admin)
        updated = admin_add_team_member(team["id"], AdminTeamMemberAdd(user_id=self.other.user_id), self.db, self.admin)
        self.assertEqual(updated["members_count"], 2)
        third = User(user_id=uuid4(), uid="third-google", first_name="Third", last_name="Member",
                     email="third@example.com", phone="1234567892", school_name="Example College",
                     role="user", account_status="active")
        self.db.add(third)
        self.db.flush()
        self.db.add(EventRegistration(event_id=event.event_id, user_id=third.user_id, status="verified"))
        self.db.commit()
        with self.assertRaises(HTTPException) as full:
            admin_add_team_member(team["id"], AdminTeamMemberAdd(user_id=third.user_id), self.db, self.admin)
        self.assertEqual(full.exception.status_code, 409)
        self.assertEqual(self.db.scalar(select(func.count()).select_from(Team_Info).where(Team_Info.team_id == team["id"])), 2)

    def test_admin_free_registration_and_last_admin_protection(self):
        event = self.make_event(name="Free Registration")
        registration = admin_create_registration(AdminRegistrationCreate(event_id=event.event_id,
            user_id=self.attendee.user_id), self.db, self.admin)
        self.assertEqual(registration.source, "admin")
        self.assertEqual(registration.status, "verified")
        with self.assertRaises(HTTPException) as last_admin:
            update_user_status(self.admin.user_id, UserStatusUpdate(account_status="inactive"), self.db, self.admin)
        self.assertEqual(last_admin.exception.status_code, 409)
        self.assertEqual(self.db.get(User, self.admin.user_id).account_status, "active")

    def test_payment_rejection_requires_reason_and_updates_related_records(self):
        event = self.make_event(name="Payment Event", fees=Decimal("75.00"))
        registration = EventRegistration(event_id=event.event_id, user_id=self.attendee.user_id, status="awaiting_verification")
        order_id = "CAT-RUNTIME-ORDER"
        checkout = Checkout(order_id=order_id, user_id=self.attendee.user_id, event_ids=[event.event_id],
                            team_names={}, amount=Decimal("75.00"), status="submitted")
        transaction = Transaction(user_id=self.attendee.user_id, amount=Decimal("75.00"), order_id=order_id,
                                  order_status="awaiting_verification")
        self.db.add_all([registration, checkout, transaction])
        self.db.commit()
        with self.assertRaises(ValueError):
            TransactionStatusUpdate(order_status="rejected")
        reviewed = update_transaction_status(transaction.transaction_id,
            TransactionStatusUpdate(order_status="rejected", review_reason="Payment reference is invalid"), self.db, self.admin)
        self.assertEqual(reviewed.order_status, "rejected")
        self.assertEqual(reviewed.reviewed_by, self.admin.user_id)
        self.assertEqual(reviewed.review_reason, "Payment reference is invalid")
        self.assertEqual(self.db.get(Checkout, order_id).status, "rejected")
        self.assertEqual(self.db.scalar(select(EventRegistration.status).where(EventRegistration.registration_id == registration.registration_id)), "rejected")


if __name__ == "__main__":
    unittest.main()
