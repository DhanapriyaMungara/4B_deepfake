# =========================================================
# SECUREX PYDANTIC SCHEMAS
# =========================================================

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List


# =========================================================
# REGISTER
# =========================================================

class RegisterRequest(BaseModel):

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )


# =========================================================
# LOGIN
# =========================================================

class LoginRequest(BaseModel):

    email: EmailStr

    password: str


# =========================================================
# USER RESPONSE
# =========================================================

class UserResponse(BaseModel):

    id: int

    email: EmailStr


# =========================================================
# LOGIN RESPONSE
# =========================================================

class LoginResponse(BaseModel):

    message: str

    access_token: str

    token_type: str

    user: UserResponse


# =========================================================
# ANALYSIS REQUEST
# =========================================================

class AnalysisRequest(BaseModel):

    content: str = Field(
        min_length=1,
        max_length=10000
    )

    input_type: str = Field(
        default="text",
        max_length=30
    )


# =========================================================
# ANALYSIS RESPONSE
# =========================================================

class AnalysisResponse(BaseModel):

    # -----------------------------------------------------
    # BASIC INFORMATION
    # -----------------------------------------------------

    id: int

    input_type: str

    # -----------------------------------------------------
    # THREAT RESULT
    # -----------------------------------------------------

    is_threat: bool

    risk_score: int = Field(
        ge=0,
        le=100
    )

    risk_level: str

    threat_type: Optional[str] = None

    confidence: int = Field(
        ge=0,
        le=100
    )

    # -----------------------------------------------------
    # EXPLANATION
    # -----------------------------------------------------

    reasons: List[str] = Field(
        default_factory=list
    )

    indicators: List[str] = Field(
        default_factory=list
    )

    # -----------------------------------------------------
    # PRIVACY
    # -----------------------------------------------------

    masked_content: Optional[str] = None

    sensitive_data_detected: bool = False

    detected_sensitive_types: List[str] = Field(
        default_factory=list
    )

    # -----------------------------------------------------
    # URL ANALYSIS
    # -----------------------------------------------------

    urls: List[str] = Field(
        default_factory=list
    )

    # -----------------------------------------------------
    # ACTION
    # -----------------------------------------------------

    recommended_action: str

    # -----------------------------------------------------
    # ANALYSIS INFORMATION
    # -----------------------------------------------------

    analysis_source: str

    # -----------------------------------------------------
    # AWARENESS
    # -----------------------------------------------------

    awareness_updated: bool = False

    # -----------------------------------------------------
    # TIMESTAMP
    # -----------------------------------------------------

    created_at: str