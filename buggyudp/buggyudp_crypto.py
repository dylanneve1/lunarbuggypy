import hmac
import hashlib

SECRET_KEY = b"458F225A651BB28E373CC3237C42B"
# Known clients: mapping from hashed client id to the original ID (for reference)
KNOWN_CLIENTS = {
    hmac.new(SECRET_KEY, b"JwC2b8JP0M", hashlib.sha256).hexdigest(): "JwC2b8JP0M"
}

def verify_client_id(hashed_client_id):
    """Verify if the provided hashed client ID is known."""
    return hashed_client_id in KNOWN_CLIENTS
