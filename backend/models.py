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


# =========================================================
# MEDIA ANALYSES (PS-CYBER-02)
# =========================================================
# Stores metadata & assessment results only — NEVER raw media.
# =========================================================

class MediaAnalysis(Base):
    __tablename__ = "media_analyses"

    id = Column(BigInteger, primary_key=True)
    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    media_type = Column(String(20), nullable=False)  # image | audio | video
    original_filename = Column(String(255), nullable=False)
    media_sha256 = Column(String(64), nullable=False, index=True)
    file_size_bytes = Column(BigInteger, nullable=False)
    mime_type = Column(String(100), nullable=False)

    # User-facing category:
    #   "Potentially manipulated"
    #   "No strong manipulation indicators detected"
    #   "Inconclusive"
    #   "Model unavailable"
    assessment_category = Column(String(80), nullable=False)
    primary_model_id = Column(String(200))
    primary_model_version = Column(String(100))

    # NOTE: uncalibrated model score (0.0 - 1.0) is stored separately
    # from any calibrated probability metadata.
    manipulation_score = Column(String(32))  # float serialized or NULL
    score_is_calibrated = Column(String(10), nullable=False, default="false")
    confidence_note = Column(Text)
    summary_explanation = Column(Text)
    recommended_action = Column(Text)
    quality_summary_json = Column(Text)
    provenance_summary_json = Column(Text)
    tools_executed_json = Column(Text)
    report_json = Column(Text)

    processing_time_ms = Column(Integer, nullable=False, default=0)
    consent_acknowledged = Column(String(10), nullable=False, default="true")
    temp_file_deleted = Column(String(10), nullable=False, default="true")

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

    detector_results = relationship(
        "DetectorResult",
        back_populates="media_analysis",
        cascade="all, delete-orphan"
    )
    evidence_items = relationship(
        "MediaEvidence",
        back_populates="media_analysis",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "media_type IN ('image', 'audio', 'video')",
            name="check_media_type"
        ),
        CheckConstraint(
            "file_size_bytes >= 0",
            name="check_media_file_size"
        ),
        CheckConstraint(
            "processing_time_ms >= 0",
            name="check_media_processing_time"
        ),
    )


class DetectorResult(Base):
    __tablename__ = "detector_results"

    id = Column(BigInteger, primary_key=True)
    media_analysis_id = Column(
        BigInteger,
        ForeignKey("media_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    agent_name = Column(String(100), nullable=False)
    model_id = Column(String(200))
    model_version = Column(String(100))
    task_scope = Column(String(120))  # e.g., image_deepfake_classification
    status = Column(String(40), nullable=False)  # completed | unavailable | error | skipped
    predicted_label = Column(String(100))
    raw_manipulation_score = Column(String(32))
    raw_authentic_score = Column(String(32))
    score_is_calibrated = Column(String(10), nullable=False, default="false")
    details_json = Column(Text)
    processing_time_ms = Column(Integer, nullable=False, default=0)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

    media_analysis = relationship("MediaAnalysis", back_populates="detector_results")


class MediaEvidence(Base):
    __tablename__ = "media_evidence"

    id = Column(BigInteger, primary_key=True)
    media_analysis_id = Column(
        BigInteger,
        ForeignKey("media_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    source_agent = Column(String(100), nullable=False)
    severity = Column(String(20), nullable=False)  # info | warning | indicator | limitation
    category = Column(String(60), nullable=False)
    message = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

    media_analysis = relationship("MediaAnalysis", back_populates="evidence_items")


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id = Column(BigInteger, primary_key=True)
    model_id = Column(String(200), nullable=False)
    model_version = Column(String(100))
    media_type = Column(String(20), nullable=False)
    dataset_name = Column(String(200), nullable=False)
    condition_name = Column(String(100), nullable=False)  # original | jpeg_compressed | resized | noisy | ...
    sample_count = Column(Integer, nullable=False, default=0)
    accuracy = Column(String(32))
    precision_score = Column(String(32))
    recall_score = Column(String(32))
    f1_score = Column(String(32))
    roc_auc = Column(String(32))
    fpr = Column(String(32))
    fnr = Column(String(32))
    eer = Column(String(32))
    avg_processing_ms = Column(Integer)
    peak_ram_mb = Column(String(32))
    confusion_matrix_json = Column(Text)
    notes = Column(Text)

    evaluated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp()
    )

