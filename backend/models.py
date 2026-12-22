from sqlalchemy import (
    Column,
    BigInteger,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import relationship
from database import Base


# =========================================================
# USERS
# =========================================================

class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(Text, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

    analyses = relationship(
        "Analysis",
        back_populates="user",
        cascade="all, delete-orphan"
    )


# =========================================================
# ANALYSES
# =========================================================

class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(BigInteger, primary_key=True)
    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )
    input_type = Column(String(30), nullable=False)
    risk_score = Column(Integer, nullable=False)
    risk_level = Column(String(30), nullable=False)
    threat_type = Column(String(100))
    masked_content = Column(Text)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

    user = relationship("User", back_populates="analyses")

    __table_args__ = (
        CheckConstraint(
            "risk_score >= 0 AND risk_score <= 100",
            name="check_risk_score"
        ),
    )


# =========================================================
# AWARENESS PATTERNS
# =========================================================
# One row = one threat family.
# Channel counts are aggregated inside that row.
# =========================================================

class AwarenessPattern(Base):
    __tablename__ = "awareness_patterns"

    id = Column(BigInteger, primary_key=True)

    threat_type = Column(String(100), nullable=False, unique=True)

    # Total number of critical detections for this threat family.
    detection_count = Column(Integer, nullable=False, default=1)

    # Channel-specific counts.
    message_count = Column(Integer, nullable=False, default=0)
    email_count = Column(Integer, nullable=False, default=0)
    url_count = Column(Integer, nullable=False, default=0)
    screenshot_count = Column(Integer, nullable=False, default=0)
    other_count = Column(Integer, nullable=False, default=0)

    title = Column(String(255), nullable=False)
    description = Column(Text)
    recommended_action = Column(Text)

    first_detected = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

    last_detected = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

    __table_args__ = (
        CheckConstraint(
            "detection_count >= 0",
            name="check_awareness_detection_count"
        ),
        CheckConstraint(
            "message_count >= 0",
            name="check_awareness_message_count"
        ),
        CheckConstraint(
            "email_count >= 0",
            name="check_awareness_email_count"
        ),
        CheckConstraint(
            "url_count >= 0",
            name="check_awareness_url_count"
        ),
        CheckConstraint(
            "screenshot_count >= 0",
            name="check_awareness_screenshot_count"
        ),
        CheckConstraint(
            "other_count >= 0",
            name="check_awareness_other_count"
        ),
    )
