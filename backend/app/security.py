import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

JWT_SECRET = os.getenv("JWT_SECRET", "")
ACCESS_MINUTES = 15
REFRESH_DAYS = 7

hasher = PasswordHasher()


def hash_password(password):
    return hasher.hash(password)  # ya lleva el salt dentro


def check_password(password, password_hash):
    try:
        return hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(user):
    expires = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_MINUTES)

    payload = {
        "sub": str(user["_id"]),
        "role": user["role"],
        "exp": expires
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def read_access_token(token):
    # devuelve el id del usuario, o None si el token no vale
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])["sub"]
    except jwt.InvalidTokenError:
        return None


def create_refresh_token():
    return secrets.token_urlsafe(32)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()
