"""Write the payment tracking headers to the configured Google spreadsheet.

Run from the backend directory with its environment configured:
    python scripts/initialize_payment_sheet.py
"""
from pathlib import Path
import sys

import gspread

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.services.google_oauth import load_google_credentials


HEADERS = [
    "Transaction ID",
    "Registration Number",
    "First Name",
    "Last Name",
    "Email",
    "Phone",
    "School",
    "Order ID",
    "Amount (INR)",
    "UTR",
    "Payment Status",
    "Payment Screenshot (Drive)",
    "Submitted At (UTC)",
]


def main() -> None:
    credentials = load_google_credentials()
    spreadsheet = gspread.authorize(credentials).open_by_key(settings.GOOGLE_SPREADSHEET_ID)
    worksheet = spreadsheet.sheet1
    worksheet.update("A1:M1", [HEADERS], value_input_option="RAW")
    print(f"Wrote {len(HEADERS)} headers to {spreadsheet.title} / {worksheet.title}")


if __name__ == "__main__":
    main()
