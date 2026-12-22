# =========================================================
# SECUREX AUTHENTICATION ROUTES
# =========================================================

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import User

from schemas import (
    LoginRequest,
    LoginResponse
)

from auth import (
    hash_password,
    verify_password,
    create_access_token
)


# =========================================================
# ROUTER
# =========================================================

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# =========================================================
# LOGIN / AUTO CREATE USER
# =========================================================

@router.post(
    "/login",
    response_model=LoginResponse
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):

    # -----------------------------------------------------
    # CHECK WHETHER USER ALREADY EXISTS
    # -----------------------------------------------------

    user = (
        db.query(User)
        .filter(User.email == request.email)
        .first()
    )


    # -----------------------------------------------------
    # NEW USER
    # -----------------------------------------------------

    if user is None:

        user = User(
            email=request.email,
            password_hash=hash_password(
                request.password
            )
        )

        db.add(user)
        db.commit()
        db.refresh(user)


    # -----------------------------------------------------
    # EXISTING USER
    # -----------------------------------------------------

    else:

        # Existing email must use its existing password.
        if not verify_password(
            request.password,
            user.password_hash
        ):

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect password.",
                headers={
                    "WWW-Authenticate": "Bearer"
                }
            )


    # -----------------------------------------------------
    # CREATE JWT
    # -----------------------------------------------------

    access_token = create_access_token({
        "sub": str(user.id)
    })


    # -----------------------------------------------------
    # RESPONSE
    # -----------------------------------------------------

    return {
        "message": "Login successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email
        }
    }