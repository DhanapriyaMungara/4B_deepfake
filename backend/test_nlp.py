from privacy_engine import sanitize_content
from nlp_engine import ask_ollama


# =========================================================
# SECUREX FULL NLP PIPELINE TEST
# =========================================================

test_cases = [

    {
        "name": "SAFE MESSAGE",
        "content": """
        Hi, your college meeting is scheduled for tomorrow
        at 10:00 AM in Room 204. Please bring your ID card.
        """
    },

    {
        "name": "SUSPICIOUS MESSAGE",
        "content": """
        Your account activity requires verification.
        Please review your account immediately using the
        link provided in this message.
        """
    },

    {
        "name": "PHISHING MESSAGE",
        "content": """
        URGENT: Your bank account will be permanently blocked
        today. Verify your account immediately by clicking
        the link below and entering your login details and OTP.
        """
    },

    {
        "name": "FINANCIAL SCAM",
        "content": """
        Congratulations! You have won a cash reward of
        50,000. To receive your prize, pay a small processing
        fee immediately and provide your bank details.
        """
    },

    {
        "name": "REMOTE ACCESS SCAM",
        "content": """
        Your computer has been infected with a serious virus.
        Call our support team immediately and install remote
        access software so our technician can fix your device.
        """
    }
]


# =========================================================
# RUN TESTS
# =========================================================

print("\n")
print("=" * 70)
print("              SECUREX NLP TEST")
print("=" * 70)


for test in test_cases:

    print("\n")
    print("-" * 70)
    print(test["name"])
    print("-" * 70)

    original = test["content"].strip()

    print("\nORIGINAL:")
    print(original)

    # -----------------------------------------------------
    # PRIVACY ENGINE
    # -----------------------------------------------------

    privacy_result = sanitize_content(
        original
    )

    sanitized = privacy_result[
        "sanitized_content"
    ]

    print("\nSANITIZED:")
    print(sanitized)

    print("\nSENSITIVE DATA:")
    print(
        privacy_result[
            "sensitive_data_detected"
        ]
    )

    print(
        "DETECTED TYPES:",
        privacy_result[
            "detected_types"
        ]
    )

    # -----------------------------------------------------
    # NLP ENGINE
    # -----------------------------------------------------

    print("\nAnalyzing...")

    result = ask_ollama(
        sanitized
    )

    print("\nRESULT:")

    print(
        "Threat:",
        result.get("is_threat")
    )

    print(
        "Threat Type:",
        result.get("threat_type")
    )

    print(
        "Risk Score:",
        result.get("risk_score")
    )

    print(
        "Risk Level:",
        result.get("risk_level")
    )

    print(
        "Confidence:",
        result.get("confidence")
    )

    print("\nReasons:")

    for reason in result.get(
        "reasons",
        []
    ):

        print(
            "-",
            reason
        )

    print("\nRecommended Action:")

    print(
        result.get(
            "recommended_action"
        )
    )

    print(
        "\nAnalysis Source:",
        result.get(
            "analysis_source"
        )
    )

    if result.get("ai_error"):

        print(
            "\nAI Notice:",
            result["ai_error"]
        )


print("\n")
print("=" * 70)
print("              SECUREX NLP TEST COMPLETE")
print("=" * 70)