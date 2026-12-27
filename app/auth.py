
import os
import uuid
import hmac
import hashlib
import base64
import json
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from dotenv import load_dotenv

from .database import get_db
from .models import User
from .schemas import RegisterRequest, LoginRequest, EvalTokenRequest


load_dotenv()

router = APIRouter(prefix="/api", tags=["Authentication"])
security = HTTPBearer()

SECRET_KEY = os.getenv("SECRET_KEY", "development-secret-change-me")


# Hash passwords before storing them
def hash_password(password: str) -> str:
    salt = os.urandom(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        200000
    )

    return (
        base64.b64encode(salt).decode()
        + ":"
        + base64.b64encode(hashed).decode()
    )


# Verify a password during login
def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_text, hash_text = stored_hash.split(":")
        salt = base64.b64decode(salt_text)
        expected_hash = base64.b64decode(hash_text)

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            salt,
            200000
        )

        return hmac.compare_digest(actual_hash, expected_hash)

    except Exception:
        return False


# Create a signed bearer token
def create_token(user_id: str) -> str:
    payload = {
        "user_id": user_id,
        "expires": int(time.time()) + 86400
    }

    encoded = base64.urlsafe_b64encode(
        json.dumps(payload).encode()
    ).decode().rstrip("=")

    signature = hmac.new(
        SECRET_KEY.encode(),
        encoded.encode(),
        hashlib.sha256
    ).hexdigest()

    return encoded + "." + signature


# Validate the bearer token
def decode_token(token: str) -> str:
    try:
        encoded, signature = token.split(".", 1)

        expected_signature = hmac.new(
            SECRET_KEY.encode(),
            encoded.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(signature, expected_signature):
            raise ValueError("Invalid signature")

        padded = encoded + "=" * (-len(encoded) % 4)
        payload = json.loads(
            base64.urlsafe_b64decode(padded)
        )

        if payload["expires"] < int(time.time()):
            raise ValueError("Token expired")

        return payload["user_id"]

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired bearer token"
        )


# Get the authenticated user
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    user_id = decode_token(credentials.credentials)

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user


# User registration
@router.post("/auth/register")
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):
    existing = db.query(User).filter(
        User.email == request.email
    ).first()

    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        id=str(uuid.uuid4()),
        name=request.name,
        email=request.email,
        password_hash=hash_password(request.password),
        address=request.address,
        city=request.city,
        diet=request.diet,
        allergens=request.allergens,
        budget=request.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "Registration successful",
        "token": create_token(user.id)
    }


# User login
@router.post("/auth/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == request.email
    ).first()

    if not user or not user.password_hash or not verify_password(
        request.password,
        user.password_hash
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return {
        "message": "Login successful",
        "token": create_token(user.id)
    }


# Required automated evaluation token endpoint
@router.post("/eval/token")
def create_eval_token(
    request: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    user = User(
        id=str(uuid.uuid4()),
        name="Evaluation User",
        email=f"eval-{uuid.uuid4()}@twiggy.local",
        address="Evaluation address",
        city=request.city,
        diet=request.diet,
        allergens=request.allergens,
        budget=request.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {"token": create_token(user.id)}
