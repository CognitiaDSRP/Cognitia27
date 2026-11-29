from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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

@app.get("/")
def root():
    return {"message": "Catalyst API is running"}
