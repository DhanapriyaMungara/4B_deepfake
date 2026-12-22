# =========================================================
# SECUREX AWARENESS V2 LOGIC TEST
# =========================================================

# This test focuses on the aggregation rules without requiring
# a live database. It mirrors the intended behavior of V2.

from collections import defaultdict


def aggregate(events):
    result = defaultdict(lambda: {
        "total": 0,
        "message": 0,
        "email": 0,
        "url": 0,
        "screenshot": 0,
        "other": 0,
    })

    for threat_type, input_type, critical in events:
        if not critical or not threat_type:
            continue

        item = result[threat_type]
        item["total"] += 1

        if input_type in item:
            item[input_type] += 1
        else:
            item["other"] += 1

    return result


cases = [
    ("Phishing", "message", True),
    ("Phishing", "email", True),
    ("Phishing", "message", True),
    ("Scam", "url", True),
    ("Phishing", "email", True),
    ("Phishing", "message", False),  # should NOT enter awareness
]

actual = aggregate(cases)

assert actual["Phishing"]["total"] == 4
assert actual["Phishing"]["message"] == 2
assert actual["Phishing"]["email"] == 2
assert actual["Phishing"]["url"] == 0

assert actual["Scam"]["total"] == 1
assert actual["Scam"]["url"] == 1

assert len(actual) == 2

print("PASS | Phishing total = 4")
print("PASS | Phishing message = 2")
print("PASS | Phishing email = 2")
print("PASS | Scam URL = 1")
print("PASS | Non-critical detection ignored")
print("\nAwareness V2 logic test PASSED")
