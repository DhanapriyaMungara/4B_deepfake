# =========================================================
# SECUREX LOCAL ML + FUSION ENGINE
# =========================================================
#
# Purpose:
# 1. Receive SANITIZED content only.
# 2. Run the existing deterministic detector.py.
# 3. Run the saved local Text ML model.
# 4. Fuse Detector + ML into one final SecureX result.
# 5. Never depend on Ollama or an internet API.
#
# Current models:
#   securex_text_ml.joblib
#   securex_url_ml.joblib
#
# Important:
#   The current URL model was trained on UCI's 30 engineered
#   website features. It is NOT directly applied to a raw URL
#   until a proper feature extractor is available.
#
# =========================================================

import math
from pathlib import Path

import joblib

from detector import analyze_message


# =========================================================
# CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent

TEXT_MODEL_PATH = BASE_DIR / "securex_text_ml.joblib"
URL_MODEL_PATH = BASE_DIR / "securex_url_ml.joblib"
RAW_URL_MODEL_PATH = BASE_DIR / "securex_raw_url_ml.joblib"

# =========================================================
# LOAD MODELS
# =========================================================

TEXT_MODEL = None
URL_MODEL_BUNDLE = None
RAW_URL_MODEL = None

def load_ml_models():
    """
    Load the saved SecureX ML models.

    Loading failure must NOT stop the rule-based detector.
    """

    global TEXT_MODEL
    global URL_MODEL_BUNDLE
    global RAW_URL_MODEL

    # -----------------------------------------------------
    # TEXT MODEL
    # -----------------------------------------------------

    try:
        if TEXT_MODEL_PATH.exists():
            TEXT_MODEL = joblib.load(TEXT_MODEL_PATH)
        else:
            TEXT_MODEL = None

    except Exception as error:
        print("SecureX Text ML load error:", error)
        TEXT_MODEL = None

    # -----------------------------------------------------
    # URL MODEL
    # -----------------------------------------------------

    try:
        if URL_MODEL_PATH.exists():
            URL_MODEL_BUNDLE = joblib.load(URL_MODEL_PATH)
        else:
            URL_MODEL_BUNDLE = None

    except Exception as error:
        print("SecureX URL ML load error:", error)
        URL_MODEL_BUNDLE = None

    try:
        if RAW_URL_MODEL_PATH.exists():
            RAW_URL_MODEL = joblib.load(
                RAW_URL_MODEL_PATH
            )
        else:
            RAW_URL_MODEL = None
    except Exception:
        RAW_URL_MODEL = None

# Load once when the backend imports this module.
load_ml_models()


# =========================================================
# HELPERS
# =========================================================

def clamp_score(value, minimum=0, maximum=100):
    """
    Force a value into the SecureX 0-100 risk range.
    """

    try:
        value = float(value)
    except (TypeError, ValueError):
        value = 0

    return max(
        minimum,
        min(value, maximum)
    )


def calculate_risk_level(score):
    """
    Convert a 0-100 score into the SecureX risk level.
    """

    score = clamp_score(score)

    if score >= 80:
        return "CRITICAL"

    if score >= 60:
        return "HIGH"

    if score >= 30:
        return "MEDIUM"

    return "LOW"


def sigmoid(value):
    """
    Convert an SVM decision value into a smooth 0-1 value.

    This is NOT a calibrated probability.
    It is only used as a normalized ML risk-strength signal
    for fusion.
    """

    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.5

    # Prevent extreme exp() values.
    value = max(-20, min(value, 20))

    return 1.0 / (1.0 + math.exp(-value))


# =========================================================
# TEXT ML ANALYSIS
# =========================================================

def analyze_text_ml(content: str) -> dict:
    """
    Run the saved Text ML model.

    Labels:
        0 = legitimate
        1 = malicious

    Returns a normalized SecureX-style ML result.
    """

    if not content or not content.strip():

        return {
            "available": False,
            "is_malicious": False,
            "malicious_score": 0,
            "confidence": 0,
            "prediction": 0,
            "analysis_source": "text_ml_unavailable"
        }

    if TEXT_MODEL is None:

        return {
            "available": False,
            "is_malicious": False,
            "malicious_score": 0,
            "confidence": 0,
            "prediction": 0,
            "analysis_source": "text_ml_unavailable"
        }

    try:

        prediction = int(
            TEXT_MODEL.predict(
                [content]
            )[0]
        )

        # -------------------------------------------------
        # LinearSVC decision function
        # -------------------------------------------------

        try:

            decision = float(
                TEXT_MODEL.decision_function(
                    [content]
                )[0]
            )

            malicious_strength = sigmoid(
                decision
            )

        except Exception:

            # If decision_function is unavailable,
            # use the binary prediction only.

            malicious_strength = (
                1.0
                if prediction == 1
                else 0.0
            )

        malicious_score = round(
            malicious_strength * 100
        )

        confidence = round(
            abs(
                malicious_strength - 0.5
            ) * 200
        )

        return {
            "available": True,
            "is_malicious": prediction == 1,
            "malicious_score": clamp_score(
                malicious_score
            ),
            "confidence": clamp_score(
                confidence
            ),
            "prediction": prediction,
            "analysis_source": "text_ml"
        }

    except Exception as error:

        print(
            "SecureX Text ML analysis error:",
            error
        )

        return {
            "available": False,
            "is_malicious": False,
            "malicious_score": 0,
            "confidence": 0,
            "prediction": 0,
            "analysis_source": "text_ml_error"
        }

def analyze_url_ml(url: str = None, url_features=None) -> dict:
    """
    URL ML analysis.

    Supports two modes:

    1. Raw URL ML
       Uses securex_raw_url_ml.joblib when a URL string is provided.

    2. Legacy 30-feature URL ML
       Uses securex_url_ml.joblib when a validated 30-feature
       dictionary is provided.

    We never invent URL features.
    """

    # =====================================================
    # RAW URL ML
    # =====================================================

    if url and RAW_URL_MODEL is not None:

        try:

            # Pipeline expects a list of raw URL strings.
            prediction = int(
                RAW_URL_MODEL["model"].predict(
                    [str(url)]
                )[0]
            )

            model = RAW_URL_MODEL["model"]

            # LinearSVC does not provide predict_proba().
            # decision_function is converted into a bounded
            # confidence-like score for SecureX.
            decision = float(
                model.decision_function(
                    [str(url)]
                )[0]
            )

            # Convert decision magnitude into 0-100 confidence.
            confidence = clamp_score(
                abs(decision) * 50
            )

            # Dataset labels:
            # 0 = legitimate
            # 1 = phishing
            phishing_score = (
                clamp_score(
                    50 + (decision * 25)
                )
                if prediction == 1
                else clamp_score(
                    50 + (decision * 25)
                )
            )

            return {
                "available": True,
                "is_phishing": prediction == 1,
                "phishing_score": int(
                    phishing_score
                ),
                "confidence": int(
                    confidence
                ),
                "analysis_source": "raw_url_ml",
                "model_version": "raw_url_char_tfidf_v1"
            }

        except Exception as error:

            print(
                "SecureX Raw URL ML analysis error:",
                error
            )


    # =====================================================
    # LEGACY 30-FEATURE URL ML
    # =====================================================

    if not URL_MODEL_BUNDLE:

        return {
            "available": False,
            "analysis_source": "url_ml_unavailable"
        }

    if not url_features:

        return {
            "available": False,
            "analysis_source": "url_ml_waiting_for_features"
        }

    try:

        model = URL_MODEL_BUNDLE["model"]
        feature_names = URL_MODEL_BUNDLE["features"]

        row = []

        for feature_name in feature_names:

            if feature_name not in url_features:
                raise ValueError(
                    f"Missing URL feature: {feature_name}"
                )

            row.append(
                int(
                    url_features[
                        feature_name
                    ]
                )
            )

        prediction = int(
            model.predict(
                [row]
            )[0]
        )

        # 0 = legitimate
        # 1 = phishing

        if hasattr(
            model,
            "predict_proba"
        ):

            probabilities = model.predict_proba(
                [row]
            )[0]

            phishing_probability = float(
                probabilities[1]
            )

        else:

            phishing_probability = (
                1.0
                if prediction == 1
                else 0.0
            )

        return {
            "available": True,
            "is_phishing": prediction == 1,
            "phishing_score": round(
                clamp_score(
                    phishing_probability * 100
                )
            ),
            "confidence": round(
                clamp_score(
                    abs(
                        phishing_probability
                        - 0.5
                    ) * 200
                )
            ),
            "analysis_source": "url_ml"
        }

    except Exception as error:

        print(
            "SecureX URL ML analysis error:",
            error
        )

        return {
            "available": False,
            "analysis_source": "url_ml_error"
        }

# =========================================================
# FUSION ENGINE
# =========================================================

def fuse_results(
    detector_result: dict,
    text_ml_result: dict,
    url_ml_result: dict | None = None,
    input_type: str = "text"
) -> dict:
    """
    Combine SecureX detection signals.

    Priority:
        1. Detector provides the explainable security baseline.
        2. Text ML adds learned malicious-pattern evidence.
        3. URL ML is used only when valid 30-feature input exists.

    For current SIH text/email analysis:
        Detector = 70%
        Text ML  = 30%

    For raw URLs without a validated URL feature vector:
        Detector remains the primary decision source.

    Final score is ALWAYS 0-100.
    """

    # =====================================================
    # DETECTOR SIGNAL
    # =====================================================

    detector_score = clamp_score(
        detector_result.get(
            "risk_score",
            0
        )
    )

    detector_confidence = clamp_score(
        detector_result.get(
            "confidence",
            0
        )
    )

    detector_threat = (
        detector_result.get(
            "threat_type"
        )
    )

    detector_level = calculate_risk_level(
        detector_score
    )

    # =====================================================
    # TEXT ML SIGNAL
    # =====================================================

    text_available = bool(
        text_ml_result
        and text_ml_result.get(
            "available",
            False
        )
    )

    text_score = clamp_score(
        (
            text_ml_result.get(
                "malicious_score",
                0
            )
            if text_available
            else 0
        )
    )

    text_confidence = clamp_score(
        (
            text_ml_result.get(
                "confidence",
                0
            )
            if text_available
            else 0
        )
    )

    # =====================================================
    # URL ML SIGNAL
    # =====================================================

    url_available = bool(
        url_ml_result
        and url_ml_result.get(
            "available",
            False
        )
    )

    url_score = clamp_score(
        (
            url_ml_result.get(
                "phishing_score",
                0
            )
            if url_available
            else 0
        )
    )

    # =====================================================
    # FUSION
    # =====================================================

    # -----------------------------------------------------
    # URL ML available
    # -----------------------------------------------------
    #
    # Use it together with detector.
    #

    if url_available:

        final_score = round(
            detector_score * 0.70
            + url_score * 0.30
        )

        analysis_source = (
            "detector_plus_url_ml"
        )

    # -----------------------------------------------------
    # Text ML available
    # -----------------------------------------------------

    elif text_available:

        final_score = round(
            detector_score * 0.70
            + text_score * 0.30
        )

        analysis_source = (
            "detector_plus_text_ml"
        )

    # -----------------------------------------------------
    # ML unavailable
    # -----------------------------------------------------

    else:

        final_score = round(
            detector_score
        )

        analysis_source = (
            "detector_only"
        )

    # =====================================================
    # SAFETY CLAMP
    # =====================================================

    final_score = clamp_score(
        final_score
    )

    final_level = calculate_risk_level(
        final_score
    )

    # =====================================================
    # FINAL THREAT TYPE
    # =====================================================

    final_threat_type = detector_threat

    # ML alone should NOT invent a specific threat
    # category such as Phishing or Crypto.
    #
    # The detector remains responsible for
    # explainable threat naming.

    if (
        not final_threat_type
        and final_score >= 30
    ):
        final_threat_type = (
            "Suspicious / Malicious Content"
        )

    # =====================================================
    # THREAT DECISION
    # =====================================================

    is_threat = (
        final_score >= 30
    )

    # -----------------------------------------------------
    # ML can strengthen a weak rule result.
    # -----------------------------------------------------

    if (
        text_available
        and text_score >= 85
        and detector_score < 30
    ):
        is_threat = True

        if final_score < 30:
            final_score = 30

            final_level = (
                calculate_risk_level(
                    final_score
                )
            )

            if not final_threat_type:
                final_threat_type = (
                    "Suspicious / Malicious Content"
                )

    # =====================================================
    # COMBINE REASONS
    # =====================================================

    combined_reasons = []

    for reason in detector_result.get(
        "indicators",
        detector_result.get(
            "reasons",
            []
        )
    ):

        reason = str(
            reason
        ).strip()

        if (
            reason
            and reason not in combined_reasons
        ):
            combined_reasons.append(
                reason
            )

    # Add one clear ML signal.
    if text_available:

        if text_score >= 70:

            ml_reason = (
                "The local ML model detected "
                "language patterns associated "
                "with malicious content."
            )

        elif text_score <= 30:

            ml_reason = (
                "The local ML model found the "
                "content more consistent with "
                "legitimate communication."
            )

        else:

            ml_reason = (
                "The local ML model produced "
                "a mixed-confidence result."
            )

        if ml_reason not in combined_reasons:

            combined_reasons.append(
                ml_reason
            )

    if url_available:

        if url_score >= 70:

            url_reason = (
                "The URL ML model detected "
                "phishing-related URL characteristics."
            )

        else:

            url_reason = (
                "The URL ML model found lower "
                "phishing likelihood."
            )

        if url_reason not in combined_reasons:

            combined_reasons.append(
                url_reason
            )

    combined_reasons = (
        combined_reasons[:6]
    )

    # =====================================================
    # RECOMMENDED ACTION
    # =====================================================

    if final_level == "CRITICAL":

        recommended_action = (
            "Do not click links, share OTPs or "
            "passwords, send money, or follow "
            "the requested instructions. "
            "Verify the sender through an official channel."
        )

    elif final_level == "HIGH":

        recommended_action = (
            "Do not provide personal information "
            "or payment. Verify the sender independently "
            "before taking action."
        )

    elif final_level == "MEDIUM":

        recommended_action = (
            "Be cautious. Verify the sender and "
            "links before responding or providing information."
        )

    else:

        recommended_action = (
            detector_result.get(
                "recommended_action",
                "Continue to use normal security precautions."
            )
        )

        # =====================================================
    # FINAL CONFIDENCE
    # =====================================================
    #
    # Confidence is evidence-based.
    #
    # The deterministic detector is the primary
    # security signal because its indicators are
    # directly explainable.
    #
    # ML confidence is used as supporting evidence.
    # We do NOT simply average the two.
    # =====================================================

    final_confidence = detector_confidence

    if text_available:

        # ML agrees with the threat decision.
        ml_agrees = (
            (
                final_score >= 30
                and text_score >= 50
            )
            or
            (
                final_score < 30
                and text_score < 50
            )
        )

        if ml_agrees:

            # Agreement increases confidence.
            final_confidence = round(
                detector_confidence * 0.80
                + text_confidence * 0.20
                + 8
            )

        else:

            # Disagreement lowers confidence slightly,
            # but the detector remains dominant.
            final_confidence = round(
                detector_confidence * 0.85
                + text_confidence * 0.15
            )

    if url_available:

        url_confidence = clamp_score(
            url_ml_result.get(
                "confidence",
                0
            )
        )

        url_agrees = (
            (
                final_score >= 30
                and url_score >= 50
            )
            or
            (
                final_score < 30
                and url_score < 50
            )
        )

        if url_agrees:

            final_confidence = round(
                final_confidence * 0.80
                + url_confidence * 0.20
                + 8
            )

        else:

            final_confidence = round(
                final_confidence * 0.85
                + url_confidence * 0.15
            )

    # -----------------------------------------------------
    # Strong final evidence
    # -----------------------------------------------------

    if final_score >= 80 and detector_confidence >= 80:

        final_confidence = max(
            final_confidence,
            85
        )

    elif final_score >= 60 and detector_confidence >= 70:

        final_confidence = max(
            final_confidence,
            75
        )

    # Final safety bound.
    final_confidence = int(
        clamp_score(
            final_confidence,
            0,
            99
        )
    )

    # =====================================================
    # FINAL RESULT
    # =====================================================

    return {
        "is_threat": is_threat,
        "risk_score": int(
            final_score
        ),
        "risk_level": final_level,
        "threat_type": final_threat_type,
        "confidence": int(
            clamp_score(
                final_confidence
            )
        ),
        "reasons": combined_reasons,
        "recommended_action": recommended_action,
        "analysis_source": analysis_source,

        # Useful internally/debugging.
        "detector_score": int(
            detector_score
        ),
        "detector_level": detector_level,
        "text_ml_score": (
            int(text_score)
            if text_available
            else None
        ),
        "url_ml_score": (
            int(url_score)
            if url_available
            else None
        ),

        # Preserve detector URL information.
        "urls": detector_result.get(
            "urls",
            []
        ),
        "suspicious_urls": detector_result.get(
            "suspicious_urls",
            []
        )
    }


# =========================================================
# MAIN SECUREX ANALYSIS FUNCTION
# =========================================================

def analyze_securex(
    content: str,
    input_type: str = "text",
    url_features: dict | None = None
) -> dict:
    """
    Main SecureX analysis entry point.

    Input:
        content     -> SANITIZED text
        input_type  -> text/message/email/url/screenshot
        url_features -> optional validated 30-feature URL vector

    Flow:

        SANITIZED CONTENT
              ↓
        detector.py
              +
        Text ML
              +
        optional URL ML
              ↓
            FUSION
              ↓
       FINAL SECUREX RESULT
    """

    # =====================================================
    # EMPTY INPUT
    # =====================================================

    if not content or not content.strip():

        return {
            "is_threat": False,
            "risk_score": 0,
            "risk_level": "LOW",
            "threat_type": None,
            "confidence": 0,
            "reasons": [
                "No content was provided."
            ],
            "recommended_action": (
                "No analysis could be performed."
            ),
            "analysis_source": "empty_input",
            "urls": [],
            "suspicious_urls": []
        }

    # =====================================================
    # DETECTOR
    # =====================================================

    detector_result = analyze_message(
        content
    )

    # =====================================================
    # TEXT ML
    # =====================================================
    #
    # Screenshot OCR text can also come through here.
    #

    text_ml_result = (
    analyze_text_ml(content)
    if input_type in {"message", "email"}
    else {"available": False, "analysis_source": "text_ml_skipped"}
)

    # =====================================================
    # URL ML
    # =====================================================
    #
    # Normally None for a raw pasted URL.
    #
    # It will only run when a proper 30-feature
    # vector is supplied.
    #
    url_ml_result = (
    analyze_url_ml(
        url=content,
        url_features=url_features
    )
    if input_type == "url"
    else {
        "available": False,
        "analysis_source": "url_ml_skipped"
    }
)
    # =====================================================
    # FUSION
    # =====================================================

    final_result = fuse_results(
        detector_result=detector_result,
        text_ml_result=text_ml_result,
        url_ml_result=url_ml_result,
        input_type=input_type
    )

    return final_result


# =========================================================
# BACKWARD-COMPATIBLE FUNCTION
# =========================================================

def ask_ollama(
    content: str
) -> dict:
    """
    Backward-compatible name.

    Older SecureX code may already call ask_ollama().
    We keep the function name so existing imports do not
    immediately break.

    IMPORTANT:
    It no longer starts Ollama.

    It now uses:
        detector.py
        +
        local Text ML
        +
        Fusion
    """

    return analyze_securex(
        content=content,
        input_type="text"
    )