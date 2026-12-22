# =========================================================
# SECUREX FASTAPI APPLICATION
# =========================================================

import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import test_database_connection
from auth_routes import router as auth_router
from analysis_routes import router as analysis_router
from media_routes import router as media_router


# =========================================================
# CREATE FASTAPI APPLICATION
# =========================================================

app = FastAPI(
    title="SecureX API",
    description="Privacy-first cybersecurity and multimodal deepfake authenticity verification platform (PS-CYBER-02)",
    version="2.0.0"
)


# =========================================================
# CORS CONFIGURATION
# =========================================================

_cors_env = os.getenv("SECUREX_CORS_ORIGINS", "")
_allowed_origins = (
    [o.strip() for o in _cors_env.split(",") if o.strip()]
    if _cors_env.strip()
    else [
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ]
)

app.add_middleware(
    CORSMiddleware,

    allow_origins=_allowed_origins,

    allow_credentials=True,

    allow_methods=["*"],

    allow_headers=["*"],
)


# =========================================================
# AUTHENTICATION ROUTES
# =========================================================

app.include_router(auth_router)


# =========================================================
# ANALYSIS ROUTES
# =========================================================

app.include_router(analysis_router)


# =========================================================
# MEDIA AUTHENTICITY ROUTES (PS-CYBER-02)
# =========================================================

app.include_router(media_router)


# =========================================================
# HOME / API STATUS
# =========================================================

@app.get("/")
def root():

    return {
        "application": "SecureX",
        "status": "running",
        "message": "SecureX backend is working."
    }


# =========================================================
# DATABASE CONNECTION TEST
# =========================================================

@app.get("/database-test")
def database_test():

    connected = test_database_connection()

    if connected:

        return {
            "application": "SecureX",
            "database": "securex_db",
            "status": "connected",
            "message": "SecureX is successfully connected to PostgreSQL."
        }

    return {
        "application": "SecureX",
        "database": "securex_db",
        "status": "connection failed",
        "message": "SecureX could not connect to PostgreSQL."
    }