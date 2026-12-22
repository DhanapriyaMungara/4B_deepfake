from privacy_engine import sanitize_content


# =========================================================
# SECUREX PRIVACY ENGINE TEST
# =========================================================

test_messages = [

    {
        "name": "No Sensitive Data",
        "message": (
            "Good morning. Our Computer Networks class "
            "starts at 10 AM. Please bring your assignment."
        )
    },

    {
        "name": "Email and Phone",
        "message": (
            "My email is testuser@gmail.com and "
            "my phone number is 9876543210."
        )
    },

    {
        "name": "OTP",
        "message": (
            "Your verification code is 483921. "
            "Do not share this OTP with anyone."
        )
    },

    {
        "name": "UPI",
        "message": (
            "Please send the payment to secureuser@upi."
        )
    },

    {
        "name": "Card Number",
        "message": (
            "My card number is 4111 1111 1111 1111."
        )
    },

    {
        "name": "Multiple Sensitive Data",
        "message": (
            "My email is victim@example.com, phone is 9876543210, "
            "OTP is 583921 and card number is 4111 1111 1111 1111."
        )
    }
]


# =========================================================
# RUN TESTS
# =========================================================

print("\n")
print("=" * 70)
print("              SECUREX PRIVACY ENGINE TEST")
print("=" * 70)


for test in test_messages:

    print("\n")
    print("-" * 70)
    print(f"TEST: {test['name']}")
    print("-" * 70)

    print("\nORIGINAL:")
    print(test["message"])

    result = sanitize_content(
        test["message"]
    )

    print("\nSANITIZED:")
    print(result["sanitized_content"])

    print("\nSENSITIVE DATA DETECTED:")
    print(result["sensitive_data_detected"])

    print("\nDETECTED TYPES:")

    if result["detected_types"]:

        for data_type in result["detected_types"]:
            print(f"  - {data_type}")

    else:

        print("  - None")

    print("\nDETECTION COUNT:")
    print(result["detection_count"])


print("\n")
print("=" * 70)
print("              PRIVACY TEST COMPLETE")
print("=" * 70)