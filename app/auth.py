import jwt
import os
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from functools import wraps
from flask import request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash


class JWTAuthService:
    """
    JWT Authentication Service for handling token generation, validation, and user authentication.
    """
    
    def __init__(self, secret_key: Optional[str] = None, algorithm: str = "HS256"):
        """
        Initialize the JWT Authentication Service.
        
        Args:
            secret_key: Secret key for JWT encoding/decoding. Defaults to environment variable.
            algorithm: Algorithm for JWT encoding. Defaults to "HS256".
        """
        self.secret_key = secret_key or os.getenv("JWT_SECRET_KEY", "your-secret-key-change-this")
        self.algorithm = algorithm
        self.access_token_expiration = int(os.getenv("ACCESS_TOKEN_EXPIRY", 3600))  # 1 hour
        self.refresh_token_expiration = int(os.getenv("REFRESH_TOKEN_EXPIRY", 604800))  # 7 days
    
    def generate_tokens(self, user_id: str, email: str, roles: list = None) -> Dict[str, str]:
        """
        Generate access and refresh tokens for a user.
        
        Args:
            user_id: Unique identifier for the user.
            email: User's email address.
            roles: List of user roles (optional).
        
        Returns:
            Dictionary containing access_token and refresh_token.
        """
        payload = {
            "user_id": user_id,
            "email": email,
            "roles": roles or [],
            "iat": datetime.utcnow(),
            "type": "access"
        }
        
        payload["exp"] = datetime.utcnow() + timedelta(seconds=self.access_token_expiration)
        access_token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
        
        # Refresh token payload
        refresh_payload = {
            "user_id": user_id,
            "email": email,
            "iat": datetime.utcnow(),
            "type": "refresh"
        }
        refresh_payload["exp"] = datetime.utcnow() + timedelta(seconds=self.refresh_token_expiration)
        refresh_token = jwt.encode(refresh_payload, self.secret_key, algorithm=self.algorithm)
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "expires_in": self.access_token_expiration
        }
    
    def verify_token(self, token: str, token_type: str = "access") -> Tuple[bool, Optional[Dict]]:
        """
        Verify and decode a JWT token.
        
        Args:
            token: The JWT token to verify.
            token_type: Type of token ('access' or 'refresh').
        
        Returns:
            Tuple of (is_valid, payload). Returns (False, None) if invalid.
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            
            if payload.get("type") != token_type:
                return False, None
            
            return True, payload
        
        except jwt.ExpiredSignatureError:
            return False, None
        except jwt.InvalidTokenError:
            return False, None
        except Exception:
            return False, None
    
    def refresh_access_token(self, refresh_token: str) -> Tuple[bool, Optional[str]]:
        """
        Generate a new access token using a refresh token.
        
        Args:
            refresh_token: Valid refresh token.
        
        Returns:
            Tuple of (success, new_access_token).
        """
        is_valid, payload = self.verify_token(refresh_token, token_type="refresh")
        
        if not is_valid:
            return False, None
        
        tokens = self.generate_tokens(
            user_id=payload["user_id"],
            email=payload["email"],
            roles=payload.get("roles", [])
        )
        
        return True, tokens["access_token"]
    
    def hash_password(self, password: str) -> str:
        """
        Hash a password for secure storage.
        
        Args:
            password: Plain text password.
        
        Returns:
            Hashed password string.
        """
        return generate_password_hash(password, method="pbkdf2:sha256")
    
    def verify_password(self, password: str, hashed_password: str) -> bool:
        """
        Verify a password against its hash.
        
        Args:
            password: Plain text password to verify.
            hashed_password: Hashed password to compare against.
        
        Returns:
            True if password matches, False otherwise.
        """
        return check_password_hash(hashed_password, password)
    
    def decode_token(self, token: str) -> Optional[Dict]:
        """
        Decode a token without verification (use with caution).
        
        Args:
            token: The JWT token to decode.
        
        Returns:
            Decoded payload or None if invalid.
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm], options={"verify_signature": True})
            return payload
        except Exception:
            return None


# Initialize the authentication service
auth_service = JWTAuthService()


def token_required(f):
    """
    Decorator to require valid JWT token in request headers.
    
    Expected header format: Authorization: Bearer <token>
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        
        # Check for token in Authorization header
        if "Authorization" in request.headers:
            auth_header = request.headers["Authorization"]
            try:
                token = auth_header.split(" ")[1]
            except IndexError:
                return jsonify({"error": "Invalid token format"}), 401
        
        if not token:
            return jsonify({"error": "Token is missing"}), 401
        
        is_valid, payload = auth_service.verify_token(token)
        
        if not is_valid:
            return jsonify({"error": "Invalid or expired token"}), 401
        
        # Pass user info to the route handler
        request.user = payload
        return f(*args, **kwargs)
    
    return decorated


def role_required(*required_roles):
    """
    Decorator to require specific user roles.
    
    Usage: @role_required('admin', 'moderator')
    """
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(request, 'user'):
                return jsonify({"error": "User information not found"}), 401
            
            user_roles = request.user.get("roles", [])
            
            if not any(role in user_roles for role in required_roles):
                return jsonify({"error": "Insufficient permissions"}), 403
            
            return f(*args, **kwargs)
        
        return decorated
    
    return decorator


def optional_token(f):
    """
    Decorator to optionally accept JWT token without requiring it.
    If token is provided and valid, user info is added to request.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        request.user = None
        
        if "Authorization" in request.headers:
            auth_header = request.headers["Authorization"]
            try:
                token = auth_header.split(" ")[1]
                is_valid, payload = auth_service.verify_token(token)
                if is_valid:
                    request.user = payload
            except (IndexError, Exception):
                pass
        
        return f(*args, **kwargs)
    
    return decorated
