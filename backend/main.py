# =========================================================
# SECUREX FASTAPI APPLICATION
# =========================================================

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import test_database_connection
from auth_routes import router as auth_router
from analysis_routes import router as analysis_router


# =========================================================
# CREATE FASTAPI APPLICATION
# =========================================================

app = FastAPI(
    title="SecureX API",
    description="Privacy-first cybersecurity threat detection platform",
    version="1.0.0"
)


# =========================================================
# CORS CONFIGURATION
# =========================================================

app.add_middleware(
    CORSMiddleware,

    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],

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