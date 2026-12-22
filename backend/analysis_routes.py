# =========================================================
# SECUREX ANALYSIS ROUTES
# =========================================================

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import get_db
from models import User, Analysis, AwarenessPattern
from auth import get_current_user

from privacy_engine import sanitize_content
from nlp_engine import analyze_securex

from schemas import AnalysisRequest


# =========================================================
# ROUTER
# =========================================================

router = APIRouter(
    prefix="/analysis",
    tags=["Analysis"]
)


# =========================================================
# AWARENESS HELPERS
# =========================================================

def increment_channel_count(
    record: AwarenessPattern,
    input_type: str
) -> None:
    """Increment the anonymous channel counter for one detection."""

    channel = (input_type or "other").strip().lower()

    if channel == "message":
        record.message_count += 1
    elif channel == "email":
        record.email_count += 1
    elif channel == "url":
        record.url_count += 1
    elif channel == "screenshot":
        record.screenshot_count += 1
    else:
        record.other_count += 1


def build_awareness_content(
    threat_type: str,
    sanitized_content: str
) -> dict:
    """
    Build contextual, anonymous awareness text.

    The sanitized content is used only to recognize a safe topic such as
    KYC, fake certificates, login phishing, rewards, remote access, etc.
    The original message is never stored in awareness_patterns.
    """

    threat = (threat_type or "").strip()
    text = (sanitized_content or "").lower()

    # ---------------------------------------------------------
    # PHISHING TOPICS
    # ---------------------------------------------------------

    if threat == "Phishing":

        if any(term in text for term in [
            "kyc",
            "know your customer",
            "kyc update",
            "account verification",
            "verify your account",
            "verification required",
            "verification process"
        ]):
            return {
                "title": "KYC & Account Verification Phishing",
                "description": (
                    "Scammers may send fake KYC or account-verification "
                    "requests while pretending to be a bank or trusted "
                    "service. These messages are designed to make users "
                    "share personal, banking, or verification information."
                ),
                "recommended_action": (
                    "Do not use links or contact details from the message. "
                    "Verify the KYC or account request through the "
                    "organization's official app, website, or trusted "
                    "customer-support channel."
                )
            }

        if any(term in text for term in [
            "fake certificate",
            "certificate verification",
            "certificate renewal",
            "certificate",
            "certification",
            "document verification",
            "document verification request"
        ]):
            return {
                "title": "Fake Certificate & Document Scam",
                "description": (
                    "Fraudsters may use fake certificate, certification, "
                    "or document-verification messages to appear legitimate "
                    "and pressure users into opening links, paying fees, "
                    "or sharing information."
                ),
                "recommended_action": (
                    "Verify certificates, documents, and payment requests "
                    "directly with the official institution. Do not upload "
                    "documents or pay verification fees through an unsolicited link."
                )
            }

        if any(term in text for term in [
            "login",
            "log in",
            "sign in",
            "password",
            "otp",
            "one-time password",
            "verification code",
            "reset password",
            "account locked",
            "suspicious login"
        ]):
            return {
                "title": "Fake Login & Account Phishing",
                "description": (
                    "Attackers may impersonate a trusted service and send "
                    "fake login, password-reset, OTP, or account-lock "
                    "warnings to steal credentials or verification codes."
                ),
                "recommended_action": (
                    "Do not enter passwords or OTPs through an unsolicited "
                    "link. Open the official app or website yourself and "
                    "check the account there."
                )
            }

        if any(term in text for term in [
            "bank",
            "banking",
            "debit card",
            "credit card",
            "account blocked",
            "account suspended",
            "transaction alert"
        ]):
            return {
                "title": "Bank & Financial Account Phishing",
                "description": (
                    "Scammers may impersonate banks or financial services "
                    "using urgent account, transaction, or card warnings "
                    "to trick users into revealing sensitive information."
                ),
                "recommended_action": (
                    "Contact the bank using its official app, website, or "
                    "phone number. Never share OTPs, PINs, passwords, or "
                    "card details because of an unsolicited message."
                )
            }

        return {
            "title": "Phishing Alert",
            "description": (
                "Scammers may impersonate trusted organizations and use "
                "urgent messages or suspicious links to steal information."
            ),
            "recommended_action": (
                "Verify unexpected requests through an official and trusted "
                "channel before clicking links or sharing information."
            )
        }

    # ---------------------------------------------------------
    # OTHER THREAT FAMILIES
    # ---------------------------------------------------------

    if threat in ["Financial Fraud", "Account / Payment Scam"]:
        return {
            "title": "Financial & Payment Scam",
            "description": (
                "Scammers may create urgent payment or account-related "
                "situations to make people transfer money or reveal banking information."
            ),
            "recommended_action": (
                "Do not transfer money because of an unsolicited request. "
                "Verify the request independently using a trusted channel."
            )
        }

    if threat in ["Financial / Reward Scam", "Reward / Lottery Scam"]:
        return {
            "title": "Lottery & Reward Scam",
            "description": (
                "Unexpected prizes, rewards, or lottery winnings may be used "
                "to make victims pay fake fees or reveal sensitive information."
            ),
            "recommended_action": (
                "Do not pay a fee or share sensitive information to claim an "
                "unexpected prize. Verify the offer through the official organization."
            )
        }

    if threat == "Remote Access Scam":
        return {
            "title": "Remote Access Scam",
            "description": (
                "Scammers may pretend to be technical support or another trusted "
                "service and pressure users to install remote-control software."
            ),
            "recommended_action": (
                "Never install remote-access software because of an unsolicited "
                "request. Contact the organization through its official support channel."
            )
        }

    if threat == "Cryptocurrency Scam":
        return {
            "title": "Cryptocurrency Investment & Transfer Scam",
            "description": (
                "Fraudsters may use investment, wallet, transfer, or profit promises "
                "to convince users to send cryptocurrency."
            ),
            "recommended_action": (
                "Do not send cryptocurrency because of an unsolicited investment "
                "or transfer request. Verify the platform and recipient independently."
            )
        }

    if threat == "Social Engineering":
        return {
            "title": "Social Engineering Scam",
            "description": (
                "Attackers may use urgency, trust, fear, or impersonation to "
                "pressure people into taking unsafe actions."
            ),
            "recommended_action": (
                "Pause and verify unusual requests using a separate trusted "
                "communication channel before acting."
            )
        }

    if threat == "Impersonation":
        return {
            "title": "Impersonation Scam",
            "description": (
                "Fraudsters may pretend to be a bank, company, official, friend, "
                "or other trusted person to make a request appear legitimate."
            ),
            "recommended_action": (
                "Verify the identity independently through an official website, "
                "known phone number, or another trusted channel."
            )
        }

    if threat == "Suspicious Link":
        return {
            "title": "Suspicious Link Alert",
            "description": (
                "Suspicious or shortened links can redirect users to fraudulent "
                "websites designed to steal information or deliver scams."
            ),
            "recommended_action": (
                "Do not open unsolicited links. Navigate to the official website "
                "yourself instead of using the link."
            )
        }

    return {
        "title": f"{threat or 'Cyber Threat'} Alert",
        "description": (
            f"SecureX detected a repeated {threat.lower() if threat else 'cyber-threat'} "
            "pattern. Similar requests should be verified before taking action."
        ),
        "recommended_action": (
            "Verify suspicious requests through a trusted channel before responding."
        )
    }


def upsert_awareness(
    db: Session,
    threat_type: str,
    input_type: str,
    sanitized_content: str,
    fallback_action: str
) -> None:
    """
    Keep exactly one anonymous awareness record per threat family.
    Update aggregate counts and the contextual awareness message.
    """

    awareness_content = build_awareness_content(
        threat_type=threat_type,
        sanitized_content=sanitized_content
    )

    existing = (
        db.query(AwarenessPattern)
        .filter(
            AwarenessPattern.threat_type == threat_type
        )
        .first()
    )

    if existing:
        existing.detection_count += 1
        increment_channel_count(existing, input_type)
        existing.last_detected = func.current_timestamp()
        existing.title = awareness_content["title"]
        existing.description = awareness_content["description"]
        existing.recommended_action = (
            awareness_content["recommended_action"]
            or fallback_action
        )
        return

    record = AwarenessPattern(
        threat_type=threat_type,
        detection_count=1,
        message_count=0,
        email_count=0,
        url_count=0,
        screenshot_count=0,
        other_count=0,
        title=awareness_content["title"],
        description=awareness_content["description"],
        recommended_action=(
            awareness_content["recommended_action"]
            or fallback_action
        )
    )

    increment_channel_count(record, input_type)
    db.add(record)


# =========================================================
# ANALYZE MESSAGE
# =========================================================

@router.post("/analyze")
def analyze_user_message(
    request: AnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):

    # =====================================================
    # 1. VALIDATE CONTENT
    # =====================================================

    content = request.content.strip()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Message content cannot be empty."
        )

    # =====================================================
    # 2. PRIVACY MASKING
    # =====================================================

    privacy_result = sanitize_content(content)
    sanitized_content = privacy_result["sanitized_content"]

    # =====================================================
    # 3. THREAT DETECTION
    # =====================================================

    detection_result = analyze_securex(
    sanitized_content,
    input_type=request.input_type
)

    risk_score = detection_result["risk_score"]
    risk_level = detection_result["risk_level"]
    threat_type = detection_result["threat_type"]
    confidence = detection_result["confidence"]
    reasons = detection_result["reasons"]
    indicators = detection_result.get("indicators", reasons)
    recommended_action = detection_result["recommended_action"]
    urls = detection_result.get("urls", [])

    # =====================================================
    # 4. SAVE PRIVATE USER ANALYSIS
    # =====================================================

    analysis_record = Analysis(
        user_id=current_user.id,
        input_type=request.input_type,
        risk_score=risk_score,
        risk_level=risk_level,
        threat_type=threat_type,
        masked_content=sanitized_content
    )

    db.add(analysis_record)

    # =====================================================
    # 5. ANONYMOUS COMMUNITY AWARENESS
    # =====================================================

    awareness_updated = False

    # Only CRITICAL detections contribute to community awareness.
    if risk_level == "CRITICAL" and threat_type:
        upsert_awareness(
            db=db,
            threat_type=threat_type,
            input_type=request.input_type,
            sanitized_content=sanitized_content,
            fallback_action=recommended_action
        )
        awareness_updated = True

    # =====================================================
    # 6. DATABASE COMMIT
    # =====================================================

    try:
        db.commit()
        db.refresh(analysis_record)

    except Exception as error:
        db.rollback()

        print(
            "ANALYSIS DATABASE ERROR:",
            error
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to save analysis result."
        )

    # =====================================================
    # 7. RESPONSE
    # =====================================================

    return {
        "id": analysis_record.id,
        "input_type": request.input_type,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "threat_type": threat_type,
        "confidence": confidence,
        "reasons": reasons,
        "indicators": indicators,
        "recommended_action": recommended_action,
        "original_content": None,
        "masked_content": sanitized_content,
        "created_at": (
            analysis_record.created_at.isoformat()
            if analysis_record.created_at
            else None
        ),
        "urls": urls,
        "sensitive_data_detected": privacy_result["sensitive_data_detected"],
        "detected_sensitive_types": privacy_result["detected_types"],
        "awareness_updated": awareness_updated
    }


# =========================================================
# COMMUNITY CYBER AWARENESS
# =========================================================

@router.get("/awareness")
def get_awareness_messages(
    db: Session = Depends(get_db)
):
    """
    Return anonymous community cyber-awareness alerts.

    No user ID
    No email
    No original message
    No masked message
    No sensitive information

    One record represents one threat family, with aggregate channel counts.
    """

    records = (
        db.query(AwarenessPattern)
        .order_by(
            AwarenessPattern.last_detected.desc()
        )
        .all()
    )

    awareness = []

    for record in records:
        channels = []

        if record.message_count:
            channels.append({
                "input_type": "message",
                "count": record.message_count
            })

        if record.email_count:
            channels.append({
                "input_type": "email",
                "count": record.email_count
            })

        if record.url_count:
            channels.append({
                "input_type": "url",
                "count": record.url_count
            })

        if record.screenshot_count:
            channels.append({
                "input_type": "screenshot",
                "count": record.screenshot_count
            })

        if record.other_count:
            channels.append({
                "input_type": "other",
                "count": record.other_count
            })

        awareness.append({
            "id": record.id,
            "threat_type": record.threat_type,
            "title": record.title,
            "description": record.description,
            "detection_count": record.detection_count,
            "channels": channels,
            "message_count": record.message_count,
            "email_count": record.email_count,
            "url_count": record.url_count,
            "screenshot_count": record.screenshot_count,
            "other_count": record.other_count,
            "recommended_action": record.recommended_action,
            "first_detected": (
                record.first_detected.isoformat()
                if record.first_detected
                else None
            ),
            "last_detected": (
                record.last_detected.isoformat()
                if record.last_detected
                else None
            )
        })

    return {
        "count": len(awareness),
        "awareness": awareness
    }
