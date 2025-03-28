import hmac
import hashlib
import os
from cryptography.fernet import Fernet
import base64

# Secret key for HMAC
SECRET_KEY = b"458F225A651BB28E373CC3237C42B"

# Generate a 32-byte key for Fernet from the SECRET_KEY (by padding or hashing)
FERNET_KEY = base64.urlsafe_b64encode(hashlib.sha256(SECRET_KEY).digest())
fernet = Fernet(FERNET_KEY)

SEPARATOR = "|||"

def generate_nonce():
    return os.urandom(12).hex()

def sign_message(message):
    """Append HMAC signature to the message.
    The returned format is: message:signature
    encrypt the message before returning
    """
    # Step 1: Sign the message
    signature = hmac.new(SECRET_KEY, message.encode(), hashlib.sha256).hexdigest()
    signed_message = f"{message}{SEPARATOR}{signature}"
    
    # Step 2: Encrypt the signed message
    encrypted = fernet.encrypt(signed_message.encode())
    return encrypted

def verify_message(encrypted_signed_message):
    """Verify HMAC signature of the signed_message.
    Returns (True, original_message) if valid, otherwise (False, original_message).
    Also decrypt the message using fernet
    """
    try:
        # Step 1: Decrypt the encrypted message
        decrypted = fernet.decrypt(encrypted_signed_message).decode()

        # Step 2: Extract message and signature
        message, received_sig = decrypted.rsplit(SEPARATOR, 1)

        # Step 3: Verify signature
        expected_sig = hmac.new(SECRET_KEY, message.encode(), hashlib.sha256).hexdigest()
        is_valid = hmac.compare_digest(expected_sig, received_sig)
        return is_valid, message
    except Exception:
        return False, None