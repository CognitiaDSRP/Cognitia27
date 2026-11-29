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
        self.assertEqual(columns, {"transaction_id", "user_id", "amount", "utr", "payment_image_url", "order_id", "order_status", "timestamp"})

    def test_registration_and_team_schema_use_event_relationships(self):
        self.assertTrue({"registration_id", "event_id", "user_id", "status"}.issubset(model_columns("registration.py", "EventRegistration")))
        self.assertTrue({"team_id", "event_id", "leader_id", "team_name", "join_code"}.issubset(model_columns("team.py", "Team")))
        self.assertEqual(model_columns("team_info.py", "Team_Info"), {"team_info_id", "team_id", "user_id"})

    def test_checkout_flow_creates_transaction_and_per_event_registration(self):
        service = (ROOT / "app" / "services" / "transaction.py").read_text(encoding="utf-8")
        self.assertIn('order_status="awaiting_verification"', service)
        self.assertIn("RegistrationRepository(db).create(EventRegistrationCreate(event_id=event.event_id", service)
        self.assertIn("checkout.status = \"submitted\"", service)
        self.assertIn("TeamInfoRepository(db).create", service)


if __name__ == "__main__":
    unittest.main()
