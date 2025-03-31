import hmac
import hashlib
import uuid
import socket
from cryptography.fernet import Fernet
import base64

# Secret key for HMAC
SECRET_KEY = b"458F225A651BB28E373CC3237C42B"

# Seperator used when appending signature
SEPARATOR = "|||"

# Generate a 32-byte key for Fernet from the SECRET_KEY (by padding or hashing)
FERNET_KEY = base64.urlsafe_b64encode(hashlib.sha256(SECRET_KEY).digest())
fernet = Fernet(FERNET_KEY)

# ------------------------------------------------------------------------------
# Function: generate_secure_client_id
# ------------------------------------------------------------------------------
# Generates a random client ID using UUID
# ------------------------------------------------------------------------------
def generate_secure_client_id():
    """Generate a new dynamic secure client ID as a hex string."""
    new_id = uuid.uuid4().hex
    return new_id

# ------------------------------------------------------------------------------
# Function: sign_message
# ------------------------------------------------------------------------------
# Signs and encrypts a message using HMAC for signature and Fernet for encrypti-
# on. Returns the encrypted data in bytes.
# ------------------------------------------------------------------------------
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

# ------------------------------------------------------------------------------
# Function: verify_message
# ------------------------------------------------------------------------------
# Decrypts and verifies a signed message using HMAC for signature and Fernet for
# decryption. Returns message validity as well as plain text message if valid.
# ------------------------------------------------------------------------------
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

# ------------------------------------------------------------------------------
# Function: perform_handshake_and_get_ports
# ------------------------------------------------------------------------------
# Takes mode and auth_port as argument, performs a handshake with the server and
# on successful authentication returns the opened service ports.
# ------------------------------------------------------------------------------
def perform_handshake_and_get_ports(mode, auth_port):
    if mode == "server":
        host = "46.7.192.25"
    elif mode is not None:
        host = mode
    else:
        host = socket.gethostname()

    server_addr = (host, auth_port)
    client_id = generate_secure_client_id()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(5)

    try:
        # Step 1: Send HANDSHAKE
        sock.sendto(sign_message(f"{client_id}:HANDSHAKE"), server_addr)

        # Step 2: Receive challenge
        data, _ = sock.recvfrom(1024)
        valid, msg = verify_message(data)
        if not valid or not msg.startswith(f"{client_id}:HANDSHAKE_ACK:"):
            print("[-] Invalid handshake ack.")
            return None, None

        nonce = msg.split(":")[2]

        # Step 3: Send NONCE_RESPONSE
        sock.sendto(sign_message(f"{client_id}:NONCE_RESPONSE:{nonce}"), server_addr)

        # Step 4: Receive port map
        data, _ = sock.recvfrom(1024)
        valid, msg = verify_message(data)
        if not valid or not msg.startswith(f"{client_id}:SERVICE_PORTS:"):
            print("[-] Failed to receive service ports.")
            return None, None

        port_payload = msg.split(":", 2)[2]
        port_map = {}
        for entry in port_payload.split(":"):
            k, v = entry.split("=")
            port_map[k] = int(v)

        print(f"[+] Authenticated. Service ports: {port_map}")
        return client_id, port_map

    except socket.timeout:
        print("[-] Auth server timed out.")
    except Exception as e:
        print(f"[!] Error during handshake: {e}")
    finally:
        sock.close()

    return None, None
