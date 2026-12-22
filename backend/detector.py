# =========================================================
# SECUREX THREAT DETECTOR
# =========================================================
#
# Purpose:
# 1. Detect phishing
# 2. Detect financial fraud
# 3. Detect credential theft
# 4. Detect OTP/password requests
# 5. Detect social engineering
# 6. Detect impersonation
# 7. Detect suspicious URLs
# 8. Detect fake rewards / lottery scams
# 9. Detect remote-access scams
# 10. Detect cryptocurrency scams
# 11. Detect threats / coercion
# 12. Return risk score, level, confidence and action
#
# IMPORTANT:
# This detector expects SANITIZED content.
#
# Privacy Engine -> Detector
#
# =========================================================

import re
from urllib.parse import urlparse


# =========================================================
# RISK THRESHOLDS
# =========================================================

CRITICAL_THRESHOLD = 80
HIGH_THRESHOLD = 60
MEDIUM_THRESHOLD = 30


# =========================================================
# URL DETECTION
# =========================================================

URL_PATTERN = re.compile(
    r"(?i)\b(?:https?://|www\.)"
    r"[^\s<>\"]+"
)


SHORTENER_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "ow.ly",
    "is.gd",
    "buff.ly",
    "cutt.ly",
    "shorturl.at",
    "rb.gy",
    "tiny.cc",
    "lnkd.in"
}


# =========================================================
# URGENCY / PRESSURE
# =========================================================

URGENT_PATTERNS = [
    r"\burgent\b",
    r"\burgently\b",
    r"\bimmediately\b",
    r"\baction\s+required\b",
    r"\bact\s+now\b",
    r"\blast\s+warning\b",
    r"\bfinal\s+warning\b",
    r"\bexpires?\s+(?:today|soon)\b",
    r"\bwithin\s+\d+\s+(?:minutes?|hours?|days?)\b",
    r"\bas\s+soon\s+as\s+possible\b",
    r"\bwithout\s+delay\b",
    r"\btoday\b.*\bverify\b",
    r"\bverify\b.*\btoday\b",
    r"\bdeadline\b",
    r"\bimmediate\s+action\b",
    r"\baccount\s+will\s+be\s+(?:blocked|suspended|closed)\b"
    r"\baccount\s+has\s+been\s+(?:blocked|suspended)\b",
    r"\bpay\s+or\b",
    r"\bpay\s+immediately\b",
    r"\bpolice\s+case\b",
    r"\blegal\s+action\b",
    r"\barrest\b",
    r"\bfine\b",
    r"\bpenalty\b",
    r"\bdisconnect\b",
    r"\bservice\s+will\s+be\s+terminated\b",
    r"\baccess\s+will\s+be\s+removed\b",
    r"\byour\s+account\s+will\b"
    r"\baccount\s+needs?\s+verification\b",
    r"\baccount\s+requires?\s+verification\b",
    r"\bverification\s+required\b",
    r"\bconfirm\s+(?:your\s+)?identity\b",
    r"\bconfirm\s+(?:your\s+)?account\b",
    r"\bconfirm\s+(?:your\s+)?details\b",
    r"\benter\s+(?:your\s+)?credentials\b",
    r"\baccount\s+details\b",
    r"\bpersonal\s+details\b",
    r"\bkyc\b",
    r"\bkyc\s+verification\b",
    r"\bcomplete\s+kyc\b",
    r"\bupdate\s+kyc\b",
    r"\bkyc\s+update\b",
    r"\bsubmit\s+(?:your\s+)?documents?\b",
    r"\benter\s+(?:your\s+)?otp\b",
    r"\bprovide\s+(?:your\s+)?otp\b",
    r"\bshare\s+(?:your\s+)?otp\b",
    r"\bsend\s+(?:your\s+)?otp\b"
    r"\bremote\s+access\b",
    r"\bremote\s+control\b",
    r"\bcontrol\s+your\s+computer\b",
    r"\baccess\s+your\s+computer\b",
    r"\baccess\s+your\s+device\b",
    r"\binstall\s+anydesk\b",
]


# =========================================================
# CREDENTIAL / ACCOUNT ACCESS
# =========================================================

CREDENTIAL_PATTERNS = [
    r"\bpassword\b",
    r"\botp\b",
    r"\bone[-\s]?time\s+password\b",
    r"\bverification\s+code\b",
    r"\bsecurity\s+code\b",
    r"\bpin\b",
    r"\bpasscode\b",
    r"\blogin\b",
    r"\bsign\s*in\b",
    r"\bverify\s+your\s+account\b",
    r"\bverify\s+account\b",
    r"\bverify\s+identity\b",
    r"\baccount\s+needs?\s+verification\b",
    r"\baccount\s+requires?\s+verification\b",
    r"\bverification\s+required\b",
    r"\bconfirm\s+(?:your\s+)?identity\b",
    r"\bconfirm\s+(?:your\s+)?account\b",
    r"\bconfirm\s+(?:your\s+)?details\b",
    r"\benter\s+(?:your\s+)?credentials\b",
    r"\baccount\s+details\b",
    r"\bpersonal\s+details\b",
    r"\bkyc\b",
    r"\bkyc\s+verification\b",
    r"\bcomplete\s+kyc\b",
    r"\bupdate\s+kyc\b",
    r"\bkyc\s+update\b",
    r"\bsubmit\s+(?:your\s+)?documents?\b",
    r"\benter\s+(?:your\s+)?otp\b",
    r"\bprovide\s+(?:your\s+)?otp\b",
    r"\bshare\s+(?:your\s+)?otp\b",
    r"\bsend\s+(?:your\s+)?otp\b"
    r"\bremote\s+access\b",
    r"\bremote\s+control\b",
    r"\bcontrol\s+your\s+computer\b",
    r"\baccess\s+your\s+computer\b",
    r"\baccess\s+your\s+device\b",
    r"\binstall\s+anydesk\b",
    r"\binstall\s+teamviewer\b",
    r"\binstall\s+rustdesk\b",
    r"\binstall\s+remote\s+desktop\b",
    r"\bdownload\s+anydesk\b",
    r"\bdownload\s+teamviewer\b",
    r"\bdownload\s+rustdesk\b",
    r"\bdownload\s+remote\s+desktop\b"

]


# =========================================================
# FINANCIAL INFORMATION
# =========================================================

FINANCIAL_PATTERNS = [
    r"\bbank\s+account\b",
    r"\bbank\s+details?\b",
    r"\baccount\s+number\b",
    r"\baccount\s+no\.?\b",
    r"\baccount\s+details\b",
    r"\bcard\s+number\b",
    r"\bcredit\s+card\b",
    r"\bdebit\s+card\b",
    r"\bupi\b",
    r"\bupi\s+id\b",
    r"\bpayment\b",
    r"\bpay\s+(?:a\s+)?(?:fee|amount|charge)\b",
    r"\bprocessing\s+fee\b",
    r"\btransfer\b",
    r"\bsend\s+money\b",
    r"\bsend\s+funds\b",
    r"\brefund\b",
    r"\bbank\s+details\b",
    r"\bfinancial\s+details\b",
    r"\baccount\s+balance\b"
    r"\baccount\s+statement\b",
    r"\btransaction\s+history\b",
    r"\btransaction\s+details\b",
    r"\btransaction\s+id\b",
    r"\btransaction\s+reference\b",
    r"\btransaction\s+number\b",
    r"\bsend\s+[\d,]+\s*(?:rupees?|rs\.?|₹)\b",
]


# =========================================================
# REWARD / LOTTERY / PRIZE
# =========================================================

REWARD_PATTERNS = [
    r"\byou\s+have\s+won\b",
    r"\byou(?:'ve|\s+have)\s+won\b",
    r"\bwon\s+(?:a\s+)?(?:cash|prize|reward)\b",
    r"\bcash\s+prize\b",
    r"\bprize\b",
    r"\breward\b",
    r"\blottery\b",
    r"\bjackpot\b",
    r"\bcongratulations\b",
    r"\blucky\s+winner\b",
    r"\bselected\s+winner\b",
    r"\bclaim\s+(?:your\s+)?(?:prize|reward)\b",
    r"\bclaim\s+now\b",
    r"\bprocessing\s+fee\b",
    r"\bactivation\s+fee\b",
    r"\bregistration\s+fee\b"
    r"\btransfer\s+fee\b",
    r"\bservice\s+fee\b",
    r"\btransaction\s+fee\b",
    r"\bprocessing\s+charge\b",
    r"\bactivation\s+charge\b",
    r"\bregistration\s+charge\b",
    r"\btransfer\s+charge\b",
    r"\bservice\s+charge\b",
    r"\btransaction\s+charge\b"
    r"\bclaim\s+(?:your\s+)?(?:prize|reward)\b",
]


# =========================================================
# THREAT / COERCION
# =========================================================

THREAT_PATTERNS = [
    r"\bwill\s+be\s+(?:blocked|suspended|closed)\b",
    r"\baccount\s+will\s+be\s+(?:blocked|suspended|closed)\b",
    r"\baccount\s+has\s+been\s+(?:blocked|suspended)\b",
    r"\bpay\s+or\b",
    r"\bpay\s+immediately\b",
    r"\bpolice\s+case\b",
    r"\blegal\s+action\b",
    r"\barrest\b",
    r"\bfine\b",
    r"\bpenalty\b",
    r"\bdisconnect\b",
    r"\bservice\s+will\s+be\s+terminated\b",
    r"\baccess\s+will\s+be\s+removed\b",
    r"\byour\s+account\s+will\b"
    r"\baccount\s+needs?\s+verification\b",
    r"\baccount\s+requires?\s+verification\b",
    r"\bverification\s+required\b",
    r"\bconfirm\s+(?:your\s+)?identity\b",
    r"\bconfirm\s+(?:your\s+)?account\b",
    r"\bconfirm\s+(?:your\s+)?details\b",
    r"\benter\s+(?:your\s+)?credentials\b",
    r"\baccount\s+details\b",
    r"\bpersonal\s+details\b",
]


# =========================================================
# REMOTE ACCESS
# =========================================================

REMOTE_ACCESS_PATTERNS = [
    r"\bremote\s+access\b",
    r"\bremote\s+control\b",
    r"\bcontrol\s+your\s+computer\b",
    r"\baccess\s+your\s+computer\b",
    r"\baccess\s+your\s+device\b",
    r"\binstall\s+anydesk\b",
    r"\binstall\s+teamviewer\b",
    r"\binstall\s+rustdesk\b",
    r"\binstall\s+remote\s+desktop\b",
    r"\bdownload\s+anydesk\b",
    r"\bdownload\s+teamviewer\b",
    r"\bdownload\s+rustdesk\b",
    r"\bgive\s+(?:us|me)\s+remote\s+access\b",
    r"\bremote\s+support\b",
    r"\btechnician\s+needs\s+access\b",
    r"\ballow\s+remote\s+access\b",
    r"\bgrant\s+remote\s+access\b",
    r"\bprovide\s+remote\s+access\b",
    r"\bremote\s+assistance\b",
    r"\bremote\s+help\b",
    r"\bremote\s+desktop\b",
    r"\bremote\s+control\s+software\b",
]


# =========================================================
# CRYPTOCURRENCY
# =========================================================
# =========================================================
# CRYPTOCURRENCY / CRYPTO SCAM PATTERNS
# =========================================================

CRYPTO_PATTERNS = [

    # -----------------------------------------------------
    # CRYPTO ASSETS / GENERAL TERMS
    # -----------------------------------------------------

    r"\bbitcoin\b",
    r"\bethereum\b",
    r"\bcrypto\b",
    r"\bcryptocurrency\b",
    r"\bcrypto\s+currency\b",

    # Stablecoins / common assets
    r"\busdt\b",
    r"\busdc\b",
    r"\bdogecoin\b",
    r"\bdoge\b",
    r"\bsolana\b",
    r"\bsol\b",
    r"\bxrp\b",
    r"\bcardano\b",
    r"\bada\b",

    # -----------------------------------------------------
    # WALLETS / EXCHANGES
    # -----------------------------------------------------

    r"\bcrypto\s+wallet\b",
    r"\bdigital\s+wallet\b",
    r"\bwallet\s+address\b",
    r"\bcrypto\s+address\b",
    r"\bblockchain\s+wallet\b",

    r"\bcoinbase\b",
    r"\bbinance\b",
    r"\bkraken\b",
    r"\bmetamask\b",
    r"\btrust\s+wallet\b",

    # -----------------------------------------------------
    # CRYPTO INVESTMENT
    # -----------------------------------------------------

    r"\bcrypto\s+investment\b",
    r"\bcrypto\s+investments?\b",
    r"\binvest\s+in\s+(?:crypto|bitcoin|ethereum)\b",
    r"\binvestment\s+in\s+(?:crypto|bitcoin|ethereum)\b",
    r"\bcrypto\s+trading\b",
    r"\bbitcoin\s+investment\b",
    r"\bcrypto\s+profit\b",
    r"\bcrypto\s+profits?\b",

    # -----------------------------------------------------
    # GUARANTEED / UNREALISTIC RETURNS
    # -----------------------------------------------------

    r"\bguaranteed\s+(?:crypto\s+)?returns?\b",
    r"\bguaranteed\s+profit\b",
    r"\bguaranteed\s+profits?\b",
    r"\bguaranteed\s+income\b",
    r"\bguaranteed\s+returns?\s+on\s+(?:crypto|bitcoin)\b",

    r"\bdouble\s+your\s+(?:crypto|bitcoin|money)\b",
    r"\bdouble\s+your\s+money\b",
    r"\btriple\s+your\s+(?:crypto|bitcoin|money)\b",
    r"\btriple\s+your\s+money\b",

    r"\b\d{2,4}%\s+(?:return|profit|returns|profits)\b",
    r"\b(?:return|profit)\s+of\s+\d{2,4}%\b",

    # -----------------------------------------------------
    # SEND / TRANSFER / DEPOSIT CRYPTO
    # -----------------------------------------------------

    r"\bsend\s+(?:bitcoin|crypto|cryptocurrency|usdt)\b",
    r"\breceive\s+(?:bitcoin|crypto|cryptocurrency|usdt)\b",
    r"\btransfer\s+(?:bitcoin|crypto|cryptocurrency|usdt)\b",
    r"\bdeposit\s+(?:bitcoin|crypto|cryptocurrency|usdt)\b",
    r"\bwithdraw\s+(?:bitcoin|crypto|cryptocurrency|usdt)\b",

    r"\bsend\s+crypto\s+to\b",
    r"\bsend\s+bitcoin\s+to\b",
    r"\bsend\s+usdt\s+to\b",
    r"\btransfer\s+crypto\s+to\b",
    r"\btransfer\s+bitcoin\s+to\b",
    r"\btransfer\s+usdt\s+to\b",

    r"\bsend\s+funds?\s+to\s+(?:my|this)\s+(?:wallet|address)\b",
    r"\btransfer\s+funds?\s+to\s+(?:my|this)\s+(?:wallet|address)\b",

    # -----------------------------------------------------
    # CRYPTO FEES / ACTIVATION / UNLOCKING
    # -----------------------------------------------------

    r"\bpay\s+(?:a\s+)?(?:crypto|bitcoin|usdt)\s+fee\b",
    r"\bpay\s+(?:a\s+)?(?:withdrawal|activation|release|processing)\s+fee\b",

    r"\bpay\s+.*\b(?:crypto|bitcoin|usdt)\b",
    r"\b(?:crypto|bitcoin|usdt)\s+fee\b",

    r"\bpay\s+to\s+(?:activate|unlock|release)\b",
    r"\b(?:activate|unlock|release)\s+your\s+(?:crypto|wallet|funds?)\b",

    # -----------------------------------------------------
    # FAKE INVESTMENT / PROFIT PROMISES
    # -----------------------------------------------------

    r"\bguaranteed\s+300%\b",
    r"\bguaranteed\s+500%\b",
    r"\bguaranteed\s+1000%\b",

    r"\bhigh\s+return\b",
    r"\bhigh\s+returns?\b",
    r"\bquick\s+profit\b",
    r"\bquick\s+profits?\b",
    r"\bfast\s+profit\b",
    r"\beasy\s+profit\b",
    r"\beasy\s+money\b",

    # -----------------------------------------------------
    # CRYPTO GIVEAWAY / AIRDROP SCAMS
    # -----------------------------------------------------

    r"\bcrypto\s+giveaway\b",
    r"\bbitcoin\s+giveaway\b",
    r"\bcrypto\s+airdrop\b",
    r"\bfree\s+(?:bitcoin|crypto|ethereum|usdt)\b",

    r"\bsend\s+.*\s+to\s+receive\s+.*\s+(?:bitcoin|crypto|usdt)\b",
    r"\bsend\s+crypto\s+and\s+receive\b",

    # -----------------------------------------------------
    # WALLET / ACCOUNT SECURITY PRESSURE
    # -----------------------------------------------------

    r"\bwallet\s+(?:will\s+be\s+)?(?:blocked|suspended|locked)\b",
    r"\bcrypto\s+account\s+(?:will\s+be\s+)?(?:blocked|suspended|locked)\b",

    r"\bverify\s+your\s+(?:crypto\s+)?wallet\b",
    r"\bverify\s+your\s+crypto\s+account\b",

    # -----------------------------------------------------
    # CRYPTO TRANSFER URGENCY
    # -----------------------------------------------------

    r"\bsend\s+(?:crypto|bitcoin|usdt)\s+now\b",
    r"\btransfer\s+(?:crypto|bitcoin|usdt)\s+now\b",
    r"\bdeposit\s+(?:crypto|bitcoin|usdt)\s+now\b",

    r"\bsend\s+(?:crypto|bitcoin|usdt)\s+immediately\b",
    r"\btransfer\s+(?:crypto|bitcoin|usdt)\s+immediately\b",

]


# =========================================================
# IMPERSONATION
# =========================================================
# =========================================================
# IMPERSONATION PATTERNS
# =========================================================

IMPERSONATION_PATTERNS = [

    # -----------------------------------------------------
    # BANK / FINANCIAL SUPPORT
    # -----------------------------------------------------

    r"\b(?:your|the)\s+bank\s+(?:security|support)\s+team\b",
    r"\bbank\s+(?:security|support)\s+team\b",
    r"\bbank\s+official\b",
    r"\bbank\s+representative\b",
    r"\bbank\s+manager\b",
    r"\bbank\s+employee\b",

    r"\bcustomer\s+care\b",
    r"\bcustomer\s+support\b",
    r"\bcustomer\s+service\b",
    r"\bsecurity\s+team\b",
    r"\baccount\s+security\s+team\b",
    r"\baccount\s+verification\s+team\b",

    # -----------------------------------------------------
    # GOVERNMENT / OFFICIAL AUTHORITIES
    # -----------------------------------------------------

    r"\bgovernment\s+official\b",
    r"\bgovernment\s+department\b",
    r"\bgovernment\s+authority\b",
    r"\bincome\s+tax\s+department\b",
    r"\bincome\s+tax\s+official\b",
    r"\bpolice\s+department\b",
    r"\bpolice\s+official\b",
    r"\bcyber\s+crime\s+official\b",
    r"\bcyber\s+crime\s+department\b",

    # -----------------------------------------------------
    # DELIVERY / COURIER
    # -----------------------------------------------------

    r"\bcourier\s+company\b",
    r"\bcourier\s+service\b",
    r"\bdelivery\s+company\b",
    r"\bdelivery\s+agent\b",
    r"\bdelivery\s+executive\b",
    r"\bpostal\s+department\b",

    # -----------------------------------------------------
    # TECH SUPPORT
    # -----------------------------------------------------

    r"\btechnical\s+support\b",
    r"\btech\s+support\b",
    r"\btechnical\s+team\b",
    r"\bmicrosoft\s+support\b",
    r"\bmicrosoft\s+security\b",
    r"\bgoogle\s+support\b",
    r"\bgoogle\s+security\b",
    r"\bapple\s+support\b",
    r"\bapple\s+security\b",

    # -----------------------------------------------------
    # BANK / FINTECH / PAYMENT SERVICES
    # -----------------------------------------------------

    r"\bsbi\b",
    r"\bsbi\s+bank\b",
    r"\bhdfc\b",
    r"\bhdfc\s+bank\b",
    r"\bicici\b",
    r"\bicici\s+bank\b",
    r"\baxis\s+bank\b",
    r"\baxis\s+bank\s+support\b",

    r"\bpaytm\s+support\b",
    r"\bpaytm\s+official\b",
    r"\bphonepe\s+support\b",
    r"\bphonepe\s+official\b",
    r"\bupi\s+support\b",
    r"\bupi\s+official\b",
    r"\bhim\s+upi\b",

    # -----------------------------------------------------
    # CORPORATE / PLATFORM SUPPORT
    # -----------------------------------------------------

    r"\bamazon\s+support\b",
    r"\bflipkart\s+support\b",
    r"\bnetflix\s+support\b",
    r"\binstagram\s+support\b",
    r"\bfacebook\s+support\b",
    r"\bwhatsapp\s+support\b",
    r"\btelegram\s+support\b",

    # -----------------------------------------------------
    # AUTHORITY / TRUST CLAIMS
    # -----------------------------------------------------

    r"\bi\s+am\s+from\s+(?:the\s+)?bank\b",
    r"\bi\s+am\s+from\s+(?:customer\s+)?support\b",
    r"\bi\s+am\s+from\s+the\s+bank\s+security\s+team\b",
    r"\bi\s+am\s+calling\s+from\s+(?:the\s+)?bank\b",
    r"\bcalling\s+from\s+(?:the\s+)?bank\b",

    r"\bthis\s+is\s+(?:the\s+)?bank\b",
    r"\bthis\s+is\s+(?:the\s+)?customer\s+support\b",
    r"\bthis\s+is\s+(?:the\s+)?security\s+team\b",

]


# =========================================================
# SOCIAL ENGINEERING
# =========================================================
SOCIAL_PATTERNS = [

    # =========================================================
    # SECRECY / KEEP IT PRIVATE
    # =========================================================

    r"\bdo\s+not\s+tell\s+anyone\b",
    r"\bdon't\s+tell\s+anyone\b",
    r"\bdo\s+not\s+share\b",
    r"\bdon't\s+share\b",
    r"\bkeep\s+this\s+secret\b",
    r"\bkeep\s+this\s+confidential\b",
    r"\bkeep\s+this\s+private\b",
    r"\bkeep\s+it\s+secret\b",
    r"\bkeep\s+it\s+confidential\b",
    r"\bkeep\s+this\s+between\s+us\b",
    r"\bthis\s+is\s+confidential\b",
    r"\bshare\s+this\s+with\s+me\b",
    r"\bdo\s+not\s+discuss\s+this\b",
    r"\bdon't\s+discuss\s+this\b",

    # =========================================================
    # TRUST / FRIEND / PERSONAL MANIPULATION
    # =========================================================

    r"\btrust\s+me\b",
    r"\byou\s+can\s+trust\s+me\b",
    r"\bi\s+am\s+your\s+friend\b",
    r"\bi'm\s+your\s+friend\b",
    r"\bi\s+am\s+your\s+childhood\s+friend\b",
    r"\bi'm\s+your\s+childhood\s+friend\b",
    r"\bchildhood\s+friend\b",
    r"\bold\s+friend\b",
    r"\bclose\s+friend\b",
    r"\byour\s+friend\b",
    r"\bthis\s+is\s+me\b",
    r"\bremember\s+me\b",
    r"\byou\s+know\s+me\b",
    r"\bwe\s+are\s+friends\b",
    r"\bplease\s+trust\s+me\b",

    # =========================================================
    # HELP / EMOTIONAL PRESSURE
    # =========================================================

    r"\bi\s+need\s+your\s+help\b",
    r"\bplease\s+help\s+me\b",
    r"\bcan\s+you\s+help\s+me\b",
    r"\bcould\s+you\s+help\s+me\b",
    r"\bhelp\s+me\s+urgently\b",
    r"\bplease\s+help\s+me\s+immediately\b",
    r"\bi\s+really\s+need\s+your\s+help\b",
    r"\bi\s+have\s+an\s+emergency\b",
    r"\bit\s+is\s+an\s+emergency\b",
    r"\bi\s+am\s+in\s+trouble\b",
    r"\bi'm\s+in\s+trouble\b",
    r"\bi\s+need\s+your\s+support\b",

    # =========================================================
    # MONEY REQUESTS
    # =========================================================

    r"\bi\s+need\s+money\b",
    r"\bi\s+need\s+some\s+money\b",
    r"\bi\s+need\s+money\s+urgently\b",
    r"\bsend\s+money\b",
    r"\bsend\s+money\s+urgently\b",
    r"\bsend\s+me\s+money\b",
    r"\bsend\s+me\s+some\s+money\b",
    r"\bsend\s+me\s+.*\b(?:money|rupees|rs\.?|₹)\b",
    r"\bgive\s+me\s+money\b",
    r"\bgive\s+me\s+.*\b(?:money|rupees|rs\.?|₹)\b",
    r"\bcan\s+you\s+lend\s+me\b",
    r"\bcould\s+you\s+lend\s+me\b",
    r"\blend\s+me\s+money\b",
    r"\bcan\s+you\s+send\s+me\b",
    r"\bcould\s+you\s+send\s+me\b",
    r"\bplease\s+send\s+me\b",
    r"\bplease\s+transfer\s+money\b",
    r"\bplease\s+send\s+the\s+money\b",

    # =========================================================
    # REPAYMENT / BORROWING PROMISES
    # =========================================================

    r"\bi\s+will\s+return\s+it\b",
    r"\bi'll\s+return\s+it\b",
    r"\bi\s+will\s+pay\s+you\s+back\b",
    r"\bi'll\s+pay\s+you\s+back\b",
    r"\bpay\s+you\s+back\b",
    r"\bpay\s+it\s+back\b",
    r"\bi\s+will\s+send\s+it\s+back\b",
    r"\bi'll\s+send\s+it\s+back\b",
    r"\bi\s+will\s+return\s+the\s+money\b",
    r"\bi'll\s+return\s+the\s+money\b",
    r"\breturn\s+it\s+within\b",
    r"\bpay\s+back\s+within\b",
    r"\bi\s+will\s+repay\b",
    r"\bi'll\s+repay\b",

    # =========================================================
    # URGENCY / PRESSURE
    # =========================================================

    r"\bdo\s+it\s+now\b",
    r"\bsend\s+it\s+now\b",
    r"\bsend\s+the\s+money\s+now\b",
    r"\bi\s+need\s+it\s+right\s+now\b",
    r"\bplease\s+do\s+it\s+quickly\b",
    r"\bplease\s+send\s+it\s+immediately\b",
    r"\bhelp\s+me\s+immediately\b",
    r"\bhelp\s+me\s+right\s+now\b",
    r"\bi\s+need\s+it\s+urgently\b",
    r"\bthis\s+is\s+urgent\b",
    r"\bit\s+is\s+urgent\b",

    # =========================================================
    # EMOTIONAL MANIPULATION
    # =========================================================

    r"\bi\s+am\s+desperate\b",
    r"\bi'm\s+desperate\b",
    r"\bplease\s+don't\s+leave\s+me\s+alone\b",
    r"\byou\s+are\s+my\s+only\s+hope\b",
    r"\byou\s+are\s+the\s+only\s+one\s+i\s+can\s+ask\b",
    r"\byou\s+are\s+the\s+only\s+person\s+i\s+can\s+trust\b",
    r"\bi\s+have\s+no\s+one\s+else\b",
    r"\bno\s+one\s+else\s+can\s+help\s+me\b",
    r"\bplease\s+don't\s+refuse\b",
    r"\bdon't\s+let\s+me\s+down\b",
    r"\bi\s+will\s+be\s+in\s+serious\s+trouble\b",

    # =========================================================
    # COERCION / THREATS / EXTORTION
    # =========================================================

    r"\botherwise\s+i\s+will\b",
    r"\bif\s+you\s+don't\b",
    r"\bif\s+you\s+do\s+not\b",
    r"\bunless\s+you\b",
    r"\bor\s+else\b",
    r"\bi\s+will\s+expose\s+you\b",
    r"\bi'll\s+expose\s+you\b",
    r"\bi\s+will\s+share\s+your\s+photos\b",
    r"\bi'll\s+share\s+your\s+photos\b",
    r"\bshare\s+your\s+photos\s+online\b",
    r"\bpost\s+your\s+photos\s+online\b",
    r"\bpublish\s+your\s+photos\b",
    r"\bput\s+your\s+photos\s+on\s+the\s+internet\b",
    r"\bkeep\s+your\s+photos\b",
    r"\bexpose\s+your\s+photos\b",
    r"\bthreaten\b",
    r"\bblackmail\b",
    r"\bblackmailing\b",
    r"\bpay\s+or\s+i\s+will\b",
    r"\bsend\s+money\s+or\s+i\s+will\b",

    # =========================================================
    # OTP / CODE MANIPULATION
    # =========================================================

    r"\bsend\s+me\s+the\s+code\b",
    r"\btell\s+me\s+the\s+otp\b",
    r"\bshare\s+the\s+otp\b",
    r"\bsend\s+me\s+the\s+otp\b",
    r"\btell\s+me\s+the\s+verification\s+code\b",
    r"\bshare\s+the\s+verification\s+code\b",
    r"\bsend\s+the\s+verification\s+code\b",
    r"\bforward\s+the\s+code\b",

    # =========================================================
    # IDENTITY / IMPERSONATION-STYLE SOCIAL MANIPULATION
    # =========================================================

    r"\bthis\s+is\s+your\s+friend\b",
    r"\bthis\s+is\s+your\s+relative\b",
    r"\bi\s+am\s+your\s+relative\b",
    r"\bi'm\s+your\s+relative\b",
    r"\bi\s+am\s+your\s+family\s+member\b",
    r"\bi'm\s+your\s+family\s+member\b",
    r"\bmy\s+phone\s+is\s+not\s+working\b",
    r"\bi\s+lost\s+my\s+phone\b",
    r"\bmy\s+phone\s+was\s+lost\b",
    r"\bi\s+changed\s+my\s+number\b",
    r"\bthis\s+is\s+my\s+new\s+number\b",

    # =========================================================
    # SECRET / SUSPICIOUS REQUESTS
    # =========================================================

    r"\bdon't\s+ask\s+questions\b",
    r"\bdo\s+not\s+ask\s+questions\b",
    r"\bjust\s+do\s+what\s+i\s+say\b",
    r"\bdon't\s+question\s+me\b",
    r"\bdo\s+not\s+question\s+me\b",
    r"\bno\s+need\s+to\s+verify\b",
    r"\bdon't\s+verify\b",
    r"\bdo\s+not\s+verify\b",
]


# =========================================================
# SUSPICIOUS LINK TERMS
# =========================================================

SUSPICIOUS_LINK_PATTERNS = [
    r"\bclick\s+(?:here|this\s+link|the\s+link)\b",
    r"\bopen\s+(?:this\s+link|the\s+link)\b",
    r"\bverify\s+(?:your\s+)?account\s+(?:here|online)\b",
    r"\blogin\s+(?:here|now)\b",
    r"\bconfirm\s+(?:your\s+)?account\s+(?:here|now)\b"
]


# =========================================================
# SAFE / LEGITIMATE CONTEXT
# =========================================================
#
# These are NOT used to automatically make a message safe.
# They only reduce the possibility of false positives when
# the message contains otherwise harmless educational/general
# language.
#
# =========================================================

SAFE_PATTERNS = [
    r"\bclass\b",
    r"\bassignment\b",
    r"\blecture\b",
    r"\bstudy\b",
    r"\bclassroom\b",
    r"\bcourse\b",
    r"\bmeeting\b",
    r"\bexam\b",
    r"\bproject\b",
    r"\bhomework\b",
    r"\breport\b",
    r"\bsubmission\b",
    r"\bdeadline\s+for\s+(?:assignment|project|submission)\b"
    r"\bdeadline\s+extended\b",
    r"\bdeadline\s+extended\s+for\s+(?:assignment|project|submission)\b",

]


# =========================================================
# UTILITY
# =========================================================

def normalize_text(text: str) -> str:
    if text is None:
        return ""

    text = str(text)

    # Normalize whitespace without destroying URL structure.
    text = re.sub(
        r"[ \t]+",
        " ",
        text
    )

    return text.strip()


# =========================================================
# FIND MATCHES
# =========================================================

def find_matches(
    text: str,
    patterns: list[str]
) -> list[str]:

    matches = []

    for pattern in patterns:
        try:
            found = re.findall(
                pattern,
                text,
                flags=re.IGNORECASE
            )

            if found:
                # re.findall can return tuples when groups exist.
                if isinstance(found[0], tuple):
                    for item in found:
                        value = " ".join(
                            str(part)
                            for part in item
                            if part
                        ).strip()

                        if value:
                            matches.append(value)
                else:
                    matches.extend(
                        str(item)
                        for item in found
                        if item
                    )

        except re.error:
            # A malformed individual pattern should never crash
            # the complete security analysis.
            continue

    # Remove duplicates while preserving order.
    unique = list(
        dict.fromkeys(
            item.lower()
            for item in matches
        )
    )

    return unique


# =========================================================
# URL ANALYSIS
# =========================================================

def analyze_urls(text: str) -> dict:

    urls = URL_PATTERN.findall(
        text
    )

    clean_urls = []

    suspicious_urls = []

    url_risk = 0

    for raw_url in urls:

        url = raw_url.rstrip(
            ".,!?;:)]}"
        )

        if not url:
            continue

        clean_urls.append(
            url
        )

        try:
            parsed = urlparse(
                url
            )

            domain = (
                parsed.netloc
                .lower()
                .split("@")[-1]
                .split(":")[0]
            )

            # -------------------------------------------------
            # Shortened URL
            # -------------------------------------------------

            if domain in SHORTENER_DOMAINS:
                suspicious_urls.append(
                    url
                )
                url_risk += 35
                continue


            # -------------------------------------------------
            # Plain HTTP
            # -------------------------------------------------

            if parsed.scheme.lower() == "http":
                suspicious_urls.append(
                    url
                )
                url_risk += 15


            # -------------------------------------------------
            # IP-address URL
            # -------------------------------------------------

            if re.fullmatch(
                r"\d{1,3}(?:\.\d{1,3}){3}",
                domain
            ):
                suspicious_urls.append(
                    url
                )
                url_risk += 25


            # -------------------------------------------------
            # Credential-looking URL
            # -------------------------------------------------

            if re.search(
                r"(?i)"
                r"(login|signin|verify|verification|"
                r"account|secure|security|update|kyc|"
                r"password|otp)",
                url
            ):
                url_risk += 10


            # -------------------------------------------------
            # Suspicious URL structure
            # -------------------------------------------------

            if re.search(
                r"(?i)"
                r"(token|otp|password|passwd|"
                r"credential|auth|secret|"
                r"account[_-]?verify)",
                url
            ):
                url_risk += 10

        except Exception:
            # Never allow URL parsing to break detection.
            continue


    url_risk = min(
        url_risk,
        60
    )

    return {
        "urls": clean_urls,
        "suspicious_urls": list(
            dict.fromkeys(
                suspicious_urls
            )
        ),
        "url_risk": url_risk
    }


# =========================================================
# THREAT TYPE
# =========================================================

def determine_threat_type(
    credential_hits: list[str],
    financial_hits: list[str],
    reward_hits: list[str],
    threat_hits: list[str],
    remote_hits: list[str],
    crypto_hits: list[str],
    impersonation_hits: list[str],
    social_hits: list[str],
    suspicious_urls: list[str],
    url_hits: list[str]
) -> str | None:

    # -------------------------------------------------------
    # Remote access has very strong priority.
    # -------------------------------------------------------

    if remote_hits:
        return "Remote Access Scam"


    # -------------------------------------------------------
    # Crypto.
    # -------------------------------------------------------

    if crypto_hits:
        return "Cryptocurrency Scam"


    # -------------------------------------------------------
    # Reward + financial.
    # -------------------------------------------------------

    if reward_hits and financial_hits:
        return "Financial / Reward Scam"


    # -------------------------------------------------------
    # Reward alone.
    # -------------------------------------------------------

    if reward_hits:
        return "Reward / Lottery Scam"


    # -------------------------------------------------------
    # Phishing.
    # -------------------------------------------------------

    if (
        credential_hits
        and (
            url_hits
            or impersonation_hits
            or threat_hits
            or financial_hits
        )
    ):
        return "Phishing"


    if (
        suspicious_urls
        and credential_hits
    ):
        return "Phishing"


    # -------------------------------------------------------
    # Financial fraud.
    # -------------------------------------------------------

    if financial_hits:
        return "Financial Fraud"


    # -------------------------------------------------------
    # Impersonation.
    # -------------------------------------------------------

    if (
        impersonation_hits
        and credential_hits
    ):
        return "Phishing"


    if impersonation_hits:
        return "Impersonation Scam"


    # -------------------------------------------------------
    # Social engineering.
    # -------------------------------------------------------

    if social_hits:
        return "Social Engineering Scam"


    # -------------------------------------------------------
    # Suspicious link.
    # -------------------------------------------------------

    if suspicious_urls:
        return "Suspicious Link"


    # -------------------------------------------------------
    # Threat.
    # -------------------------------------------------------

    if threat_hits:
        return "Threat / Coercion"


    return None


# =========================================================
# RECOMMENDED ACTION
# =========================================================

def build_recommended_action(
    risk_level: str,
    threat_type: str | None,
    has_credentials: bool,
    has_financial: bool,
    has_remote_access: bool,
    has_url: bool
) -> str:

    # =====================================================
    # CRITICAL
    # =====================================================

    if risk_level == "CRITICAL":

        if has_remote_access:
            return (
                "Do not install remote-access software or give "
                "anyone control of your device. Disconnect from "
                "the sender and contact the organization through "
                "an official channel."
            )

        if has_credentials and has_url:
            return (
                "Do not click the link or enter passwords, OTPs, "
                "PINs, or other credentials. Open the official "
                "website or app yourself and verify the alert."
            )

        if has_financial:
            return (
                "Do not send money or provide bank, card, UPI, "
                "OTP, or other financial information. Verify the "
                "request through an official channel."
            )

        return (
            "Do not follow the sender's instructions. Stop "
            "communication and verify the message through an "
            "independent official source."
        )


    # =====================================================
    # HIGH
    # =====================================================

    if risk_level == "HIGH":

        if has_credentials:
            return (
                "Do not share passwords, OTPs, PINs, or "
                "verification codes. Verify the request directly "
                "through the official service."
            )

        if has_financial:
            return (
                "Do not make payments or share financial details. "
                "Verify the request using an official contact method."
            )

        if has_url:
            return (
                "Do not open the suspicious link. Navigate to the "
                "official website or application manually."
            )

        return (
            "Treat this message with caution and independently "
            "verify the sender before taking action."
        )


    # =====================================================
    # MEDIUM
    # =====================================================

    if risk_level == "MEDIUM":

        return (
            "Do not provide sensitive information yet. Verify "
            "the request, sender and context through an official "
            "or independently obtained source."
        )


    # =====================================================
    # LOW
    # =====================================================

    return (
        "No strong threat indicators were detected. Continue "
        "to avoid sharing sensitive information and verify "
        "unexpected requests before acting."
    )


# =========================================================
# CONFIDENCE
# =========================================================

def calculate_confidence(
    score: int,
    indicator_count: int,
    threat_type: str | None,
    combination_strength: int
) -> int:

    # Base confidence.
    confidence = 30

    # Stronger scores increase confidence.
    if score >= 80:
        confidence += 35

    elif score >= 60:
        confidence += 28

    elif score >= 30:
        confidence += 20

    elif score > 0:
        confidence += 8


    # Multiple independent indicators are more reliable.
    confidence += min(
        indicator_count * 4,
        16
    )


    # Combination evidence is stronger than isolated words.
    confidence += min(
        combination_strength,
        12
    )


    # A classified threat is stronger evidence than no type.
    if threat_type:
        confidence += 5


    return max(
        0,
        min(
            confidence,
            99
        )
    )


# =========================================================
# MAIN ANALYSIS
# =========================================================

def analyze_message(
    message: str
) -> dict:

    text = normalize_text(
        message
    )

    # =====================================================
    # EMPTY INPUT
    # =====================================================

    if not text:
        return {
            "risk_score": 0,
            "risk_level": "LOW",
            "threat_type": None,
            "confidence": 0,
            "indicators": [],
            "reasons": [],
            "recommended_action": (
                "Please provide content to analyze."
            ),
            "urls": [],
            "suspicious_urls": []
        }


    # =====================================================
    # DETECT PATTERNS
    # =====================================================

    urgent_hits = find_matches(
        text,
        URGENT_PATTERNS
    )

    credential_hits = find_matches(
        text,
        CREDENTIAL_PATTERNS
    )

    financial_hits = find_matches(
        text,
        FINANCIAL_PATTERNS
    )

    reward_hits = find_matches(
        text,
        REWARD_PATTERNS
    )

    threat_hits = find_matches(
        text,
        THREAT_PATTERNS
    )

    remote_hits = find_matches(
        text,
        REMOTE_ACCESS_PATTERNS
    )

    crypto_hits = find_matches(
        text,
        CRYPTO_PATTERNS
    )

    impersonation_hits = find_matches(
        text,
        IMPERSONATION_PATTERNS
    )

    social_hits = find_matches(
        text,
        SOCIAL_PATTERNS
    )

    suspicious_link_hits = find_matches(
        text,
        SUSPICIOUS_LINK_PATTERNS
    )

    safe_hits = find_matches(
        text,
        SAFE_PATTERNS
    )


    # =====================================================
    # URL ANALYSIS
    # =====================================================

    url_analysis = analyze_urls(
        text
    )

    urls = url_analysis[
        "urls"
    ]

    suspicious_urls = url_analysis[
        "suspicious_urls"
    ]

    url_risk = url_analysis[
        "url_risk"
    ]


    # =====================================================
    # SCORE
    # =====================================================

    score = 0
    combination_strength = 0


    # -----------------------------------------------------
    # Urgency
    # -----------------------------------------------------

    score += min(
        len(urgent_hits) * 10,
        20
    )


    # -----------------------------------------------------
    # Credential indicators
    # -----------------------------------------------------

    score += min(
        len(credential_hits) * 18,
        36
    )


    # -----------------------------------------------------
    # Financial indicators
    # -----------------------------------------------------

    score += min(
        len(financial_hits) * 16,
        32
    )


    # -----------------------------------------------------
    # Reward indicators
    # -----------------------------------------------------

    score += min(
        len(reward_hits) * 18,
        36
    )


    # -----------------------------------------------------
    # Threat indicators
    # -----------------------------------------------------

    score += min(
        len(threat_hits) * 18,
        30
    )


    # -----------------------------------------------------
    # Remote access
    # -----------------------------------------------------

    score += min(
        len(remote_hits) * 25,
        40
    )


    # -----------------------------------------------------
    # Cryptocurrency
    # -----------------------------------------------------

    score += min(
        len(crypto_hits) * 18,
        30
    )


    # -----------------------------------------------------
    # Strong Cryptocurrency Scam Combinations
    # -----------------------------------------------------

    crypto_guaranteed_return = bool(
        re.search(
            r"(?:"
            r"\bguaranteed\s+(?:crypto\s+)?returns?\b|"
            r"\bguaranteed\s+profit\b|"
            r"\bguaranteed\s+profits?\b|"
            r"\bdouble\s+your\s+(?:crypto|bitcoin|money)\b|"
            r"\btriple\s+your\s+(?:crypto|bitcoin|money)\b|"
            r"\b\d{2,4}%\s+(?:return|returns|profit|profits)\b"
            r")",
            text,
            re.IGNORECASE
        )
    )


    crypto_transfer_request = bool(
        re.search(
            r"\b(?:send|transfer|deposit)\s+"
            r"(?:the\s+)?(?:cryptocurrency|crypto|bitcoin|ethereum|usdt)\b",
            text,
            re.IGNORECASE
        )
    )


    crypto_investment_context = bool(
        re.search(
            r"\b(?:crypto|cryptocurrency|bitcoin|ethereum|usdt|crypto\s+wallet)\b"
            r".*\b(?:investment|invest|return|profit|profits|earn)\b",
            text,
            re.IGNORECASE
        )
    )


    # Crypto + guaranteed/unrealistic return + urgency
    if (
        crypto_hits
        and urgent_hits
        and crypto_guaranteed_return
    ):
        score += 25
        combination_strength += 10


    # Crypto + transfer request + urgency
    if (
        crypto_hits
        and urgent_hits
        and crypto_transfer_request
    ):
        score += 20
        combination_strength += 8


    # Crypto + investment context + transfer request
    if (
        crypto_hits
        and crypto_investment_context
        and crypto_transfer_request
    ):
        score += 15
        combination_strength += 7


    # Strong minimum for a clearly fraudulent crypto combination
    if (
        crypto_hits
        and urgent_hits
        and crypto_guaranteed_return
        and crypto_transfer_request
    ):
        score = max(
            score,
            80
        )


    # -----------------------------------------------------
    # Impersonation
    # -----------------------------------------------------

    score += min(
        len(impersonation_hits) * 12,
        24
    )


    # -----------------------------------------------------
    # Social engineering
    # -----------------------------------------------------

    score += min(
        len(social_hits) * 12,
        24
    )


    # -----------------------------------------------------
    # Suspicious link language
    # -----------------------------------------------------

    score += min(
        len(suspicious_link_hits) * 8,
        16
    )


    # -----------------------------------------------------
    # URL risk
    # -----------------------------------------------------

    score += url_risk


    # =====================================================
    # COMBINATION BONUSES
    # =====================================================

    # -----------------------------------------------------
    # Credential + URL
    # -----------------------------------------------------

    if credential_hits and urls:
        score += 18
        combination_strength += 8


    # -----------------------------------------------------
    # Credential + suspicious URL
    # -----------------------------------------------------

    if credential_hits and suspicious_urls:
        score += 12
        combination_strength += 8


    # -----------------------------------------------------
    # Threat + credential
    # -----------------------------------------------------

    if threat_hits and credential_hits:
        score += 18
        combination_strength += 8


    # -----------------------------------------------------
    # Threat + urgency
    # -----------------------------------------------------

    if threat_hits and urgent_hits:
        score += 10
        combination_strength += 5


    # -----------------------------------------------------
    # Threat + urgency + URL
    # -----------------------------------------------------

    if (
        threat_hits
        and urgent_hits
        and urls
    ):
        score += 12
        combination_strength += 8


    # -----------------------------------------------------
    # Impersonation + credential
    # -----------------------------------------------------

    if (
        impersonation_hits
        and credential_hits
    ):
        score += 18
        combination_strength += 8


    # -----------------------------------------------------
    # Impersonation + credential + URL
    # -----------------------------------------------------

    if (
        impersonation_hits
        and credential_hits
        and urls
    ):
        score += 15
        combination_strength += 8


    # -----------------------------------------------------
    # Financial + credential
    # -----------------------------------------------------

    if (
        financial_hits
        and credential_hits
    ):
        score += 15
        combination_strength += 7


    # -----------------------------------------------------
    # Financial + urgency
    # -----------------------------------------------------

    if (
        financial_hits
        and urgent_hits
    ):
        score += 10
        combination_strength += 5


    # -----------------------------------------------------
    # Financial + URL
    # -----------------------------------------------------

    if (
        financial_hits
        and urls
    ):
        score += 10
        combination_strength += 6


    # -----------------------------------------------------
    # Reward + urgency
    # -----------------------------------------------------

    if (
        reward_hits
        and urgent_hits
    ):
        score += 10
        combination_strength += 6


    # -----------------------------------------------------
    # Reward + financial + urgency
    # -----------------------------------------------------

    if (
        reward_hits
        and financial_hits
        and urgent_hits
    ):
        score += 15
        combination_strength += 8


    # -----------------------------------------------------
    # Remote + urgency
    # -----------------------------------------------------

    if (
        remote_hits
        and urgent_hits
    ):
        score += 15
        combination_strength += 8


    # -----------------------------------------------------
    # Remote + impersonation
    # -----------------------------------------------------

    if (
        remote_hits
        and impersonation_hits
    ):
        score += 15
        combination_strength += 8


    # -----------------------------------------------------
    # Social + financial
    # -----------------------------------------------------

    if (
        social_hits
        and financial_hits
    ):
        score += 18
        combination_strength += 8


    # -----------------------------------------------------
    # Social + urgency
    # -----------------------------------------------------

    if (
        social_hits
        and urgent_hits
    ):
        score += 12
        combination_strength += 6


    # =====================================================
    # STRONG MINIMUM RULES
    # =====================================================
    #
    # These prevent dangerous combinations from being
    # accidentally classified too low.
    #
    # =====================================================


    # -----------------------------------------------------
    # Account verification + credential/OTP context
    # -----------------------------------------------------

    account_verification_context = bool(
        re.search(
            r"\b(?:"
            r"account\s+verification|"
            r"account\s+needs?\s+verification|"
            r"account\s+requires?\s+verification|"
            r"verification\s+required|"
            r"verify\s+your\s+account|"
            r"kyc\s+verification|"
            r"complete\s+kyc|"
            r"update\s+kyc|"
            r"kyc\s+update"
            r")\b",
            text,
            re.IGNORECASE
        )
    )


    if (
        account_verification_context
        and credential_hits
    ):
        score = max(
            score,
            30
        )

        combination_strength += 5


    # -----------------------------------------------------
    # Credential + URL
    # -----------------------------------------------------

    if (
        credential_hits
        and urls
    ):
        score = max(
            score,
            65
        )


    # -----------------------------------------------------
    # Suspicious URL + credential
    # -----------------------------------------------------

    if (
        suspicious_urls
        and credential_hits
    ):
        score = max(
            score,
            75
        )


    # -----------------------------------------------------
    # Threat + credential + URL
    # -----------------------------------------------------

    if (
        threat_hits
        and credential_hits
        and urls
    ):
        score = max(
            score,
            80
        )


    # -----------------------------------------------------
    # Impersonation + credential + URL
    # -----------------------------------------------------

    if (
        impersonation_hits
        and credential_hits
        and urls
    ):
        score = max(
            score,
            80
        )


    # -----------------------------------------------------
    # Remote access
    # -----------------------------------------------------

    if remote_hits:
        score = max(
            score,
            75
        )


    # -----------------------------------------------------
    # Financial + reward
    # -----------------------------------------------------

    if (
        financial_hits
        and reward_hits
    ):
        score = max(
            score,
            80
        )


    # -----------------------------------------------------
    # Social + urgent
    # -----------------------------------------------------

    if (
        social_hits
        and urgent_hits
    ):
        score = max(
            score,
            60
        )


    # -----------------------------------------------------
    # Financial + social
    # -----------------------------------------------------

    if (
        financial_hits
        and social_hits
    ):
        score = max(
            score,
            70
        )
    # -----------------------------------------------------
    # Strong social-engineering money scam
    # -----------------------------------------------------

    if (
        social_hits
        and financial_hits
        and urgent_hits
    ):
        score = max(
            score,
            80
        )
        combination_strength += 10

    # Fake-friend + money + urgency/secrecy
    if (
        social_hits
        and urgent_hits
        and re.search(
            r"\b(?:friend|relative|family|childhood\s+friend|"
            r"old\s+friend|close\s+friend)\b",
            text,
            re.IGNORECASE
        )
        and re.search(
            r"\b(?:money|rupees|rs\.?|₹)\b",
            text,
            re.IGNORECASE
        )
    ):
        score = max(
            score,
            75
        )
        combination_strength += 8

    # Clamp detector score to SecureX 0-100 scale.
    score = max(0, min(int(score), 100))

    # =====================================================
    # RISK LEVEL
    # =====================================================

    if score >= CRITICAL_THRESHOLD:
        risk_level = "CRITICAL"

    elif score >= HIGH_THRESHOLD:
        risk_level = "HIGH"

    elif score >= MEDIUM_THRESHOLD:
        risk_level = "MEDIUM"

    else:
        risk_level = "LOW"


    # =====================================================
    # THREAT TYPE
    # =====================================================

    threat_type = determine_threat_type(
        credential_hits=credential_hits,
        financial_hits=financial_hits,
        reward_hits=reward_hits,
        threat_hits=threat_hits,
        remote_hits=remote_hits,
        crypto_hits=crypto_hits,
        impersonation_hits=impersonation_hits,
        social_hits=social_hits,
        suspicious_urls=suspicious_urls,
        url_hits=urls
    )


    # =====================================================
    # INDICATORS / REASONS
    # =====================================================

    indicators = []


    if urgent_hits:
        indicators.append(
            "Urgency or pressure tactics detected."
        )


    if credential_hits:
        indicators.append(
            "Credential or account-verification information "
            "is being requested or referenced."
        )


    if financial_hits:
        indicators.append(
            "Financial or payment-related information or action "
            "is involved."
        )


    if reward_hits:
        indicators.append(
            "Prize, reward or lottery language was detected."
        )


    if threat_hits:
        indicators.append(
            "Threat, penalty or account-suspension language "
            "was detected."
        )


    if remote_hits:
        indicators.append(
            "Remote-access or device-control instructions "
            "were detected."
        )


    if crypto_hits:
        indicators.append(
            "Cryptocurrency or crypto-transfer language "
            "was detected."
        )


    if impersonation_hits:
        indicators.append(
            "Possible impersonation of an organization or "
            "support/security team was detected."
        )


    if social_hits:
        indicators.append(
            "Social-engineering or secrecy/manipulation "
            "language was detected."
        )


    if suspicious_urls:
        indicators.append(
            "A potentially suspicious or shortened URL "
            "was detected."
        )

    elif urls:
        indicators.append(
            "A URL was detected and should be verified before "
            "being opened."
        )


    # =====================================================
    # SAFE MESSAGE HANDLING
    # =====================================================
    #
    # We DO NOT simply set score to zero because safe words
    # exist. This prevents attackers from hiding dangerous
    # content behind harmless words.
    #
    # Safe-only messages remain low naturally.
    #
    # =====================================================

    if (
        not indicators
        and safe_hits
    ):
        score = 0
        risk_level = "LOW"
        threat_type = None


    # =====================================================
    # FINAL CONFIDENCE
    # =====================================================

    indicator_count = len(
        indicators
    )

    confidence = calculate_confidence(
        score=score,
        indicator_count=indicator_count,
        threat_type=threat_type,
        combination_strength=combination_strength
    )


    # =====================================================
    # RECOMMENDED ACTION
    # =====================================================

    recommended_action = build_recommended_action(
        risk_level=risk_level,
        threat_type=threat_type,
        has_credentials=bool(
            credential_hits
        ),
        has_financial=bool(
            financial_hits
        ),
        has_remote_access=bool(
            remote_hits
        ),
        has_url=bool(
            urls
        )
    )


    # =====================================================
    # LOW-RISK REASON
    # =====================================================

    if not indicators:

        indicators = [
            "No strong threat indicators were detected."
        ]


    # =====================================================
    # RETURN
    # =====================================================

    return {
        "risk_score": score,
        "risk_level": risk_level,
        "threat_type": threat_type,
        "confidence": confidence,
        "indicators": indicators,
        "reasons": indicators,
        "recommended_action": recommended_action,
        "urls": urls,
        "suspicious_urls": suspicious_urls
    }