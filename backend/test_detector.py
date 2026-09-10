from detector import analyze_message


def run(name: str, message: str, expected_levels: set[str], expected_type: str | None = None):
    result = analyze_message(message)
    ok_level = result["risk_level"] in expected_levels
    ok_type = expected_type is None or result["threat_type"] == expected_type
    status = "PASS" if ok_level and ok_type else "FAIL"
    print(f"{status:4} | {name:24} | {result['risk_score']:3}/100 | {result['risk_level']:8} | {result['threat_type']}")
    if status == "FAIL":
        print("      reasons:", result["reasons"])
    return ok_level and ok_type


cases = [
    ("Safe class", "Good morning! Our computer networks class is at 10 AM today. Please bring your assignment.", {"LOW"}, None),
    ("Normal thanks", "Thanks for sending the project notes. I will review them tonight.", {"LOW"}, None),
    ("Account verification", "Your account needs verification. Please confirm your details as soon as possible.", {"MEDIUM"}, None),
    ("Suspicious URL", "Please check this link immediately: https://bit.ly/secure-account", {"MEDIUM", "HIGH"}, "Suspicious Link"),
    ("Bank phishing", "URGENT! Your bank account will be suspended today. Verify your account immediately by entering your password and OTP at http://secure-login.example.com.", {"CRITICAL"}, "Phishing"),
    ("SBI KYC phishing", "SBI Security Alert: We detected unusual activity on your account. Your internet banking access will be blocked within 2 hours unless you complete KYC verification immediately. Confirm your account details here: http://sbi-secure-kyc-update.example.com/verify Do not ignore this message.", {"CRITICAL"}, "Phishing"),
    ("Financial reward scam", "Congratulations! You have won a cash prize of ₹50,000. Claim your reward immediately. Send your UPI ID, OTP and bank account details now or your prize will expire today.", {"CRITICAL"}, "Financial / Reward Scam"),
    ("Remote access", "This is your bank security team. Your account has a security problem. Install AnyDesk immediately and give us remote access to your computer.", {"CRITICAL"}, "Remote Access Scam"),
    ("Crypto scam", "Guaranteed profit from crypto investment. Send the payment now to receive double your money.", {"HIGH", "CRITICAL"}, None),
    ("Friend money request", "This is me, I need money urgently. Please send me the money and I will return it tomorrow.", {"HIGH", "CRITICAL"}, "Social Engineering"),
]

passed = 0
for case in cases:
    if run(*case):
        passed += 1

print(f"\nPassed {passed}/{len(cases)} tests")
raise SystemExit(0 if passed == len(cases) else 1)
