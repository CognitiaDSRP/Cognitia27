"""Best-effort mirror of submitted payments to Google Drive and Sheets."""
from pathlib import Path
from urllib.request import urlopen
import logging
import mimetypes

import gspread
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
import io

from app.core.config import settings
from app.models.transaction import Transaction
from app.models.user import User
from app.services.google_oauth import load_google_credentials

logger = logging.getLogger(__name__)
HEADERS = ["Transaction ID", "Registration Number", "First Name", "Last Name", "Email", "Phone", "School", "Order ID", "Amount (INR)", "UTR", "Payment Status", "Payment Screenshot (Drive)", "Submitted At (UTC)"]


def mirror_payment(transaction: Transaction, user: User) -> None:
    """Copy the screenshot and upsert its transaction row; caller handles failures."""
    registration_number = (user.university_id or "").strip()
    if not registration_number:
        raise ValueError("User has no university_id for the Drive folder")
    credentials = load_google_credentials()
    drive = build("drive", "v3", credentials=credentials, cache_discovery=False)
    sheets = gspread.authorize(credentials).open_by_key(settings.GOOGLE_SPREADSHEET_ID).sheet1

    escaped = registration_number.replace("'", "\\'")
    folders = drive.files().list(q=f"'{settings.GOOGLE_DRIVE_ROOT_ID}' in parents and name = '{escaped}' and mimeType = 'application/vnd.google-apps.folder' and trashed = false", fields="files(id)", pageSize=1, supportsAllDrives=True, includeItemsFromAllDrives=True).execute().get("files", [])
    folder_id = folders[0]["id"] if folders else drive.files().create(body={"name": registration_number, "mimeType": "application/vnd.google-apps.folder", "parents": [settings.GOOGLE_DRIVE_ROOT_ID]}, fields="id", supportsAllDrives=True).execute()["id"]

    with urlopen(transaction.payment_image_url, timeout=30) as response:
        image = response.read(15 * 1024 * 1024 + 1)
        if len(image) > 15 * 1024 * 1024:
            raise ValueError("Payment screenshot exceeds 15 MB")
        mime = response.headers.get_content_type()
    extension = mimetypes.guess_extension(mime) or ".bin"
    filename = f"transaction-{transaction.transaction_id}{extension}"
    matches = drive.files().list(q=f"'{folder_id}' in parents and name = '{filename}' and trashed = false", fields="files(id)", pageSize=1, supportsAllDrives=True, includeItemsFromAllDrives=True).execute().get("files", [])
    media = MediaIoBaseUpload(io.BytesIO(image), mimetype=mime, resumable=False)
    metadata = {"name": filename, "parents": [folder_id]}
    if matches:
        file = drive.files().update(fileId=matches[0]["id"], media_body=media, fields="id,webViewLink", supportsAllDrives=True).execute()
    else:
        file = drive.files().create(body=metadata, media_body=media, fields="id,webViewLink", supportsAllDrives=True).execute()

    row = [transaction.transaction_id, registration_number, user.first_name, user.last_name, user.email, user.phone or "", user.school_name or "", transaction.order_id, str(transaction.amount), transaction.utr or "", transaction.order_status, file.get("webViewLink", ""), transaction.timestamp.isoformat() if transaction.timestamp else ""]
    records = sheets.get_all_values()
    if not records or records[0][:len(HEADERS)] != HEADERS:
        sheets.update(range_name="A1:M1", values=[HEADERS], value_input_option="RAW")
        records = sheets.get_all_values()
    existing_row = next((i + 1 for i, values in enumerate(records[1:], start=1) if values and values[0] == str(transaction.transaction_id)), None)
    if existing_row:
        sheets.update(range_name=f"A{existing_row}:M{existing_row}", values=[row], value_input_option="RAW")
    else:
        sheets.append_row(row, value_input_option="RAW")


def try_mirror_payment(transaction: Transaction, user: User) -> None:
    try:
        mirror_payment(transaction, user)
    except Exception:
        logger.exception("Google payment mirror failed for transaction_id=%s", transaction.transaction_id)
