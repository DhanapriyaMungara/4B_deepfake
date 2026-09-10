from privacy_engine import sanitize_content
from nlp_engine import ask_ollama


message = """
URGENT! Your bank account will be blocked today.
Verify your account immediately and provide your OTP.
"""


print("ORIGINAL:")
print(message)


privacy = sanitize_content(message)

print("\nSANITIZED:")
print(privacy["sanitized_content"])


print("\nANALYZING...")


result = ask_ollama(
    privacy["sanitized_content"]
)


print("\nRESULT:")
print(result)