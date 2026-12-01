"""Dependency-free guardrails for the authoritative checkout schema."""
import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def model_columns(filename: str, class_name: str) -> set[str]:
    tree = ast.parse((ROOT / "app" / "models" / filename).read_text(encoding="utf-8"))
    model = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    return {node.target.id for node in model.body if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)}


class SchemaContractTests(unittest.TestCase):
    def test_transaction_log_is_one_checkout_and_has_no_event_id(self):
        columns = model_columns("transaction.py", "Transaction")
        self.assertEqual(columns, {"transaction_id", "user_id", "amount", "utr", "payment_image_url", "order_id", "order_status", "timestamp", "reviewed_by", "reviewed_at", "review_reason", "payment_method"})

    def test_registration_and_team_schema_use_event_relationships(self):
        self.assertTrue({"registration_id", "event_id", "user_id", "status", "source"}.issubset(model_columns("registration.py", "EventRegistration")))
        self.assertTrue({"team_id", "event_id", "leader_id", "team_name", "join_code"}.issubset(model_columns("team.py", "Team")))
        self.assertEqual(model_columns("team_info.py", "Team_Info"), {"team_id", "user_id"})

    def test_checkout_flow_creates_transaction_and_per_event_registration(self):
        service = (ROOT / "app" / "services" / "transaction.py").read_text(encoding="utf-8")
        self.assertIn('order_status="awaiting_verification"', service)
        self.assertIn("RegistrationRepository(db).create(EventRegistrationCreate(event_id=event.event_id", service)
        self.assertIn("checkout.status = \"submitted\"", service)
        self.assertIn("TeamInfoRepository(db).create", service)

    def test_roles_and_service_routes_are_declared(self):
        auth = (ROOT / "app" / "core" / "auth.py").read_text(encoding="utf-8")
        self.assertIn('user.role != "admin"', auth)
        self.assertIn('user.account_status != "active"', auth)
        routes = (ROOT / "app" / "api" / "routes" / "transaction.py").read_text(encoding="utf-8")
        self.assertIn('"/service/pending"', routes)
        self.assertIn('"/service/{transaction_id}"', routes)
        self.assertIn("verify_service_api_key", routes)

    def test_google_auth_route_and_leader_only_join_code_serialization_exist(self):
        auth_route = (ROOT / "app" / "api" / "routes" / "auth.py").read_text(encoding="utf-8")
        team_profile = (ROOT / "app" / "api" / "routes" / "registration.py").read_text(encoding="utf-8")
        self.assertIn('"/google"', auth_route)
        self.assertIn("team.join_code if team.leader_id == user.user_id else None", team_profile)

    def test_admin_user_lifecycle_has_status_audit_and_last_admin_guard(self):
        routes = (ROOT / "app" / "api" / "routes" / "user.py").read_text(encoding="utf-8")
        audit = (ROOT / "app" / "models" / "admin_audit.py").read_text(encoding="utf-8")
        migration = list((ROOT / "alembic" / "versions").glob("*_admin_user_lifecycle_audit.py"))
        self.assertIn('"/{user_id}/status"', routes)
        self.assertIn('"/{user_id}/role"', routes)
        self.assertIn("_protect_last_active_admin", routes)
        self.assertIn("AdminAuditLog", routes)
        self.assertIn("changed_fields", audit)
        self.assertEqual(len(migration), 1)

    def test_admin_registration_and_team_workflows_enforce_relationship_rules(self):
        registrations = (ROOT / "app" / "api" / "routes" / "registration.py").read_text(encoding="utf-8")
        teams = (ROOT / "app" / "api" / "routes" / "team.py").read_text(encoding="utf-8")
        self.assertIn('"/admin"', registrations)
        self.assertIn("Paid event registrations must use the attendee checkout flow", registrations)
        self.assertIn('"/admin"', teams)
        self.assertIn('"/{team_id}/members"', teams)
        self.assertIn("event.max_team_size", teams)
        self.assertIn("Attendee already belongs to a team for this event", teams)
        self.assertIn("admin_team_member_added", teams)
        team_schema = (ROOT / "app" / "schemas" / "team.py").read_text(encoding="utf-8")
        self.assertIn("Team name cannot be blank", team_schema)

    def test_payment_review_metadata_and_queue_filters_exist(self):
        transaction_route = (ROOT / "app" / "api" / "routes" / "transaction.py").read_text(encoding="utf-8")
        transaction_service = (ROOT / "app" / "services" / "transaction.py").read_text(encoding="utf-8")
        schema = (ROOT / "app" / "schemas" / "transaction.py").read_text(encoding="utf-8")
        migration = list((ROOT / "alembic" / "versions").glob("*_transaction_review_metadata.py"))
        self.assertIn("submitted_after", transaction_route)
        self.assertIn("submitted_before", transaction_route)
        self.assertIn("event_id", transaction_route)
        self.assertIn("admin_payment_", transaction_route)
        self.assertIn("reviewer_id", transaction_service)
        self.assertIn("A reason is required when rejecting a payment", schema)
        self.assertEqual(len(migration), 1)

    def test_attendance_onsite_and_dashboard_routes_are_registered(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        attendance = (ROOT / "app" / "api" / "routes" / "attendance.py").read_text(encoding="utf-8")
        registration = (ROOT / "app" / "api" / "routes" / "registration.py").read_text(encoding="utf-8")
        dashboard = (ROOT / "app" / "api" / "routes" / "admin.py").read_text(encoding="utf-8")
        attendance_model = (ROOT / "app" / "models" / "attendance.py").read_text(encoding="utf-8")
        self.assertIn("attendance.router", main)
        self.assertIn("admin.router", main)
        self.assertIn('"/on-spot"', registration)
        self.assertIn("On-site payment recorded via", registration)
        self.assertIn('"/events/{event_id}/check-in"', attendance)
        self.assertIn('"/{attendance_id}/undo"', attendance)
        self.assertIn("uq_attendance_registration", attendance_model)
        self.assertIn('"/overview"', dashboard)
        self.assertIn('"/audit-logs"', dashboard)
        auth_route = (ROOT / "app" / "api" / "routes" / "auth.py").read_text(encoding="utf-8")
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        interface = (ROOT / "static" / "admin.html").read_text(encoding="utf-8")
        self.assertIn('"/config"', auth_route)
        self.assertIn('"/dashboard"', main)
        self.assertIn("/registrations/on-spot", interface)
        self.assertIn("/attendance/events/", interface)
        self.assertIn("sessionStorage", interface)


if __name__ == "__main__":
    unittest.main()
