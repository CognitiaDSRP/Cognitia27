"""Integration smoke test: uploads a generated PNG and a test row to Google."""
from datetime import datetime, timezone
from decimal import Decimal
from email.message import Message
from io import BytesIO
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.transaction import Transaction
from app.models.user import User
from app.services import google_payment_mirror


PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000b49444154789c636000020000050001a5f645400000000049454e44ae426082"
)


class DummyResponse(BytesIO):
    headers = Message()

    def __init__(self):
        super().__init__(PNG)
        self.headers["Content-Type"] = "image/png"

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


def main() -> None:
    google_payment_mirror.urlopen = lambda *_args, **_kwargs: DummyResponse()
    user = User(
        user_id="00000000-0000-0000-0000-000000000001",
        university_id="TEST-CATALYST-MIRROR",
        first_name="Prateek Sir", last_name="Ji", email="dummy@example.invalid",
        phone="", school_name="Integration Test",
    )
    transaction = Transaction(
        transaction_id=3, user_id=user.user_id, amount=Decimal("1.00"),
        utr="DUMMY-MIRROR-TEST", payment_image_url="https://example.invalid/dummy.png",
        order_id="CAT-DUMMY-MIRROR-TEST", order_status="awaiting_verification",
        timestamp=datetime.now(timezone.utc),
    )
    google_payment_mirror.mirror_payment(transaction, user)
    print("Google Drive upload and spreadsheet upsert succeeded for vua a (TEST-CATALYST-MIRROR)")


if __name__ == "__main__":
    main()
