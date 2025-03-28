import hmac
import hashlib
import uuid
import socket
from cryptography.fernet import Fernet
import base64

SECRET_KEY = b"458F225A651BB28E373CC3237C42B"
SEPARATOR = "|||"

# Generate a 32-byte key for Fernet from the SECRET_KEY (by padding or hashing)
FERNET_KEY = base64.urlsafe_b64encode(hashlib.sha256(SECRET_KEY).digest())
fernet = Fernet(FERNET_KEY)

def generate_secure_client_id():
    """Generate a new dynamic secure client ID as a hex string."""
    new_id = uuid.uuid4().hex
    return new_id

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

def handshake_handler(client_id, sock, server_addr):
    from controludp_utils import send_with_ack
    # Step 1: Send initial handshake request
    handshake_msg = sign_message(f"{client_id}:HANDSHAKE")
    sock.settimeout(5)
    sock.sendto(handshake_msg, server_addr)
    try:
        # Step 2: Receive nonce challenge from server
        data, _ = sock.recvfrom(1024)
        valid, challenge_msg = verify_message(data)
        if not valid:
            print("Invalid challenge from server.")
            return False
        parts = challenge_msg.split(":")
        if len(parts) < 3 or parts[0] != client_id or parts[1] != "HANDSHAKE_ACK":
            print("Malformed handshake challenge.")
            return False
        nonce = parts[2]

        # Step 3: Respond to nonce challenge using send_with_ack
        challenge_response = sign_message(f"{client_id}:NONCE_RESPONSE:{nonce}")
        if send_with_ack(sock, challenge_response, server_addr, expected_ack=f"{client_id}:HANDSHAKE_SUCCESS"):
            print("Handshake acknowledged.")
            return True
        else:
            print("Failed to receive ACK for handshake.")
            return False
    except socket.timeout:
        print("Handshake timeout.")
        return False
