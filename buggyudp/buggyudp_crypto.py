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

# Seperator used when appending signature
SEPARATOR = "|||"

# ------------------------------------------------------------------------------
# Function: generate_nonce
# ------------------------------------------------------------------------------
# Generates a random 12-byte nonce represented as a hex string. Used for authen-
# ticating clients during handshake.
# ------------------------------------------------------------------------------
def generate_nonce():
    return os.urandom(12).hex()

# ------------------------------------------------------------------------------
# Function: sign_message
# ------------------------------------------------------------------------------
# Signs and encrypts a message using HMAC for signature and Fernet for encrypti-
# on. Returns the encrypted data in bytes.
# ------------------------------------------------------------------------------
def sign_message(message):
    # Generate the signature using hmac
    signature = hmac.new(SECRET_KEY, message.encode(), hashlib.sha256).hexdigest()
    # Append the signature to the end of the message
    signed_message = f"{message}{SEPARATOR}{signature}"
    # Encrypt the message using fernet encryption
    encrypted = fernet.encrypt(signed_message.encode())
    # Return encrypted and signed data in bytes
    return encrypted

# ------------------------------------------------------------------------------
# Function: verify_message
# ------------------------------------------------------------------------------
# Decrypts and verifies a signed message using HMAC for signature and Fernet for
# decryption. Returns message validity as well as plain text message if valid.
# ------------------------------------------------------------------------------
def verify_message(encrypted_signed_message):
    # Try to decrypt, data might not be valid
    try:
        # First decrypt the data and decode it from bytes
        decrypted = fernet.decrypt(encrypted_signed_message).decode()
        # Split the signature appended to the message using SEPERATOR
        message, received_sig = decrypted.rsplit(SEPARATOR, 1)
        # Compute the signature of the data
        expected_sig = hmac.new(SECRET_KEY, message.encode(), hashlib.sha256).hexdigest()
        # Compare the expected and received signature
        is_valid = hmac.compare_digest(expected_sig, received_sig)
        # Return message and it's validity
        return is_valid, message
    # Otherwise catch exception
    except Exception:
        # Invalid, no message could be decoded
        return False, None
