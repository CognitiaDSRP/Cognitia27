from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pathlib import Path
from app.core.config import settings
from app.api.routes import (
    auth,
    user,
    event,
    registration,
    team,
    team_info,
    facility,
    facility_availed,
    transaction,
    attendance,
    admin,
)
app = FastAPI(
    title = "Catalyst API",
    description= "Backend API for Catalyst Techfest",
    version="1.0.0"
)
origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])

app.include_router(user.router)
app.include_router(auth.router)
app.include_router(event.router)
app.include_router(registration.router)
app.include_router(team.router)
app.include_router(team_info.router)
app.include_router(facility.router)
app.include_router(facility_availed.router)
app.include_router(transaction.router)
app.include_router(attendance.router)
app.include_router(admin.router)

@app.get("/dashboard", include_in_schema=False)
def admin_dashboard_page():
    return FileResponse(Path(__file__).resolve().parent.parent / "static" / "admin.html")

@app.get("/")
def root():
    return {"message": "Catalyst API is running"}
