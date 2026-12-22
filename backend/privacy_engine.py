# =========================================================
# SECUREX PRIVACY ENGINE
# =========================================================
#
# Purpose:
# 1. Detect sensitive / personally identifiable information.
# 2. Redact sensitive values before threat analysis.
# 3. Preserve the surrounding message context.
# 4. Never send raw sensitive values to the detector/AI.
#
# IMPORTANT:
# The privacy engine runs BEFORE detector.py.
#
# Flow:
#
#       RAW USER CONTENT
#              |
#              v
#       PRIVACY ENGINE
#              |
#              v
#       SANITIZED CONTENT
#              |
#              v
#       DETECTOR
#
# =========================================================

import re


# =========================================================
# EMAIL
# =========================================================

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+"
    r"@[A-Za-z0-9.-]+\."
    r"[A-Za-z]{2,}\b"
)


# =========================================================
# INDIAN PHONE NUMBERS
# =========================================================
#
# Supports:
#
# +91 98765 43210
# +91-98765-43210
# +919876543210
# 98765 43210
# 9876543210
#
# =========================================================

PHONE_PATTERN = re.compile(
    r"(?<!\d)"
    r"(?:\+91[\s-]?)?"
    r"[6-9]\d{4}"
    r"[\s-]?"
    r"\d{5}"
    r"(?!\d)"
)


# =========================================================
# OTP / VERIFICATION CODE
# =========================================================
#
# Examples:
#
# OTP is 483921
# OTP: 483921
# OTP-483921
# verification code 123456
# security code: 9876
# one time password is 123456
#
# We redact ONLY the numeric secret.
# The word OTP remains because the detector needs the
# surrounding security context.
#
# =========================================================

OTP_PATTERN = re.compile(
    r"(?i)"
    r"\b"
    r"((?:otp|one[-\s]?time\s+password|"
    r"verification\s+code|security\s+code)"
    r"\s*(?:is|:|-)?\s*)"
    r"\d{4,8}"
    r"\b"
)


# =========================================================
# AADHAAR
# =========================================================
#
# Supports:
# 1234 5678 9012
# 1234-5678-9012
# 123456789012
#
# =========================================================

AADHAAR_PATTERN = re.compile(
    r"(?<!\d)"
    r"\d{4}[\s-]\d{4}[\s-]\d{4}"
    r"(?!\d)"
)

AADHAAR_COMPACT_PATTERN = re.compile(
    r"(?<!\d)"
    r"\d{12}"
    r"(?!\d)"
)


# =========================================================
# PAN
# =========================================================
#
# Indian PAN:
# ABCDE1234F
#
# =========================================================

PAN_PATTERN = re.compile(
    r"(?i)"
    r"(?<![A-Z0-9])"
    r"[A-Z]{5}\d{4}[A-Z]"
    r"(?![A-Z0-9])"
)


# =========================================================
# CARD NUMBERS
# =========================================================
#
# Supports common 13-19 digit payment card formats.
#
# Examples:
# 4111 1111 1111 1111
# 4111-1111-1111-1111
# 4111111111111111
#
# =========================================================

CARD_PATTERN = re.compile(
    r"(?<!\d)"
    r"(?:\d[ -]?){13,18}\d"
    r"(?!\d)"
)


# =========================================================
# BANK ACCOUNT NUMBERS
# =========================================================
#
# We intentionally require account-related words before the
# number so that ordinary numbers such as dates, prices,
# years, etc. are not unnecessarily redacted.
#
# =========================================================

ACCOUNT_PATTERN = re.compile(
    r"(?i)"
    r"("
    r"(?:account\s*(?:number|no\.?|num(?:ber)?)"
    r"|a/c\s*(?:number|no\.?)"
    r"|acct\.?\s*(?:number|no\.?)"
    r")"
    r"\s*[:#-]?\s*"
    r")"
    r"([A-Za-z0-9][A-Za-z0-9 -]{5,24})"
)


# =========================================================
# UPI ID
# =========================================================
#
# Example:
# rahul123@upi
# name@okaxis
# user@oksbi
#
# We do NOT treat every ordinary email as UPI.
#
# =========================================================

UPI_PATTERN = re.compile(
    r"(?i)"
    r"(?<![A-Za-z0-9._%+-])"
    r"[A-Za-z0-9._-]{2,}"
    r"@"
    r"(?:"
    r"upi|"
    r"okaxis|"
    r"oksbi|"
    r"okhdfcbank|"
    r"okicici|"
    r"paytm|"
    r"ybl|"
    r"ibl|"
    r"axl|"
    r"apl|"
    r"airtel|"
    r"icici|"
    r"sbi"
    r")"
    r"(?![A-Za-z0-9_-])"
)


# =========================================================
# IP ADDRESS
# =========================================================

IP_PATTERN = re.compile(
    r"(?<![\d.])"
    r"(?:"
    r"(?:25[0-5]|2[0-4]\d|1?\d?\d)\."
    r"){3}"
    r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
    r"(?![\d.])"
)


# =========================================================
# URL CREDENTIAL QUERY PARAMETERS
# =========================================================
#
# Example:
# https://example.com/reset?token=ABC123
#
# We preserve the URL but redact sensitive parameter values.
#
# =========================================================

URL_SECRET_PATTERN = re.compile(
    r"(?i)"
    r"([?&]"
    r"(?:token|otp|code|password|passwd|pwd|"
    r"auth|authorization|api[_-]?key|secret|"
    r"access[_-]?token|refresh[_-]?token)"
    r"="
    r")"
    r"([^&#\s]+)"
)


# =========================================================
# GENERIC LONG SECRET / IDENTIFIER
# =========================================================
#
# Only used for clearly labelled sensitive identifiers.
#
# =========================================================

LICENSE_PATTERN = re.compile(
    r"(?i)"
    r"("
    r"(?:license|licence)"
    r"\s*(?:number|no\.?|id)"
    r"\s*[:#-]?\s*"
    r")"
    r"([A-Za-z0-9-]{6,25})"
)


# =========================================================
# REPLACEMENT HELPERS
# =========================================================

def _replace_pattern(
    text: str,
    pattern: re.Pattern,
    replacement: str
) -> tuple[str, bool]:

    new_text, count = pattern.subn(
        replacement,
        text
    )

    return new_text, count > 0


# =========================================================
# SANITIZE CONTENT
# =========================================================

def sanitize_content(content: str) -> dict:
    """
    Sanitize user-provided content.

    Returns:

    {
        "sanitized_content": "...",
        "sensitive_data_detected": True/False,
        "detected_types": [...]
    }

    The original content is NEVER returned by this function.
    """

    if content is None:
        content = ""

    if not isinstance(content, str):
        content = str(content)

    if not content.strip():
        return {
            "sanitized_content": "",
            "sensitive_data_detected": False,
            "detected_types": [],
            "detection_count": 0
        }

    sanitized = content
    detected_types = []
    total_redactions = 0

    # =====================================================
    # 1. URL SECRETS
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        URL_SECRET_PATTERN,
        r"\1[URL SECRET REDACTED]"
    )

    if found:
        detected_types.append(
            "url_secret"
        )


    # =====================================================
    # 2. EMAIL
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        EMAIL_PATTERN,
        "[EMAIL REDACTED]"
    )

    if found:
        detected_types.append(
            "email"
        )


    # =====================================================
    # 3. PHONE
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        PHONE_PATTERN,
        "[PHONE REDACTED]"
    )

    if found:
        detected_types.append(
            "phone"
        )


    # =====================================================
    # 4. OTP
    # =====================================================

    def replace_otp(match: re.Match) -> str:
        prefix = match.group(1)
        return prefix + "[OTP REDACTED]"

    new_sanitized, count = OTP_PATTERN.subn(
        replace_otp,
        sanitized
    )

    if count > 0:
        sanitized = new_sanitized
        detected_types.append(
            "otp"
        )


    # =====================================================
    # 5. PAYMENT CARD (MUST RUN BEFORE AADHAAR!)
    # =====================================================
    # Running 13-19 digit card detection before 12-digit
    # Aadhaar detection prevents "4111 1111 1111 1111" from
    # being partially redacted as "[AADHAAR REDACTED] 1111".
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        CARD_PATTERN,
        "[CARD REDACTED]"
    )

    if found:
        detected_types.append(
            "card"
        )


    # =====================================================
    # 6. AADHAAR FORMATTED
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        AADHAAR_PATTERN,
        "[AADHAAR REDACTED]"
    )

    if found:
        detected_types.append(
            "aadhaar"
        )


    # =====================================================
    # 7. AADHAAR COMPACT
    # =====================================================
    #
    # This runs after card and formatted Aadhaar.
    #
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        AADHAAR_COMPACT_PATTERN,
        "[AADHAAR REDACTED]"
    )

    if found:
        detected_types.append(
            "aadhaar"
        )


    # =====================================================
    # 8. PAN
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        PAN_PATTERN,
        "[PAN REDACTED]"
    )

    if found:
        detected_types.append(
            "pan"
        )


    # =====================================================
    # 9. BANK ACCOUNT
    # =====================================================

    def replace_account(match: re.Match) -> str:
        prefix = match.group(1)
        return prefix + "[ACCOUNT REDACTED]"

    new_sanitized, count = ACCOUNT_PATTERN.subn(
        replace_account,
        sanitized
    )

    if count > 0:
        sanitized = new_sanitized
        detected_types.append(
            "account_number"
        )


    # =====================================================
    # 10. UPI ID
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        UPI_PATTERN,
        "[UPI ID REDACTED]"
    )

    if found:
        detected_types.append(
            "upi"
        )


    # =====================================================
    # 11. IP ADDRESS
    # =====================================================

    sanitized, found = _replace_pattern(
        sanitized,
        IP_PATTERN,
        "[IP ADDRESS REDACTED]"
    )

    if found:
        detected_types.append(
            "ip_address"
        )


    # =====================================================
    # 12. LICENSE NUMBER
    # =====================================================

    def replace_license(match: re.Match) -> str:
        prefix = match.group(1)
        return prefix + "[LICENSE REDACTED]"

    new_sanitized, count = LICENSE_PATTERN.subn(
        replace_license,
        sanitized
    )

    if count > 0:
        sanitized = new_sanitized
        detected_types.append(
            "license_number"
        )


    # =====================================================
    # REMOVE DUPLICATE TYPES
    # =====================================================

    detected_types = list(
        dict.fromkeys(
            detected_types
        )
    )


    # =====================================================
    # FINAL RESULT
    # =====================================================

    return {
        "sanitized_content": sanitized,
        "sensitive_data_detected": bool(
            detected_types
        ),
        "detected_types": detected_types,
        "detection_count": len(detected_types)
    }