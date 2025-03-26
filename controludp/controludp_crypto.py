import hmac
import hashlib

SECRET_KEY = b"458F225A651BB28E373CC3237C42B"
CLIENT_STATIC_ID = "JwC2b8JP0M"

def generate_secure_client_id():
    """Generate a secure hashed client ID using HMAC-SHA256."""
    return hmac.new(SECRET_KEY, CLIENT_STATIC_ID.encode(), hashlib.sha256).hexdigest()
