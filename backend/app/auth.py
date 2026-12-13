import logging
from datetime import datetime, timedelta, timezone
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from app import security
from app.db import get_db

logger = logging.getLogger("deckforge")
router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)

class RegisterData(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern="^[A-Za-z0-9_]+$")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["user", "admin"] = "user"


class LoginData(BaseModel):
    username: str = Field(max_length=30)
    password: str = Field(max_length=128)


class RefreshData(BaseModel):
    refresh_token: str = Field(max_length=200)


class UserOut(BaseModel):
    id: str
    username: str
    email: str
    role: str


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str


class AccessOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str


def database(request: Request):
    if request.app.state.client is None:
        raise HTTPException(503, "db no configurada")
    return get_db(request.app.state.client)


async def optional_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db=Depends(database)):
    if credentials is None:
        return None

    user_id = security.read_access_token(credentials.credentials)
    user = None
    
    if user_id:
        user = await db.users.find_one({"_id": ObjectId(user_id), "deleted_at": None})
    
    if user is None:
        raise HTTPException(401, "invalid token", headers={"WWW-Authenticate": "Bearer"})
    return user


async def current_user(user=Depends(optional_user)):
    if user is None:
        raise HTTPException(401, "hay que iniciar sesion", headers={"WWW-Authenticate": "Bearer"})
    return user


async def only_admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "solo para admins")


@router.post("/register", status_code=201)
async def register(data: RegisterData, db=Depends(database), current_user=Depends(optional_user)) -> UserOut:
    if data.role == "admin":
        if current_user is None or current_user["role"] != "admin":
            raise HTTPException(403, "no tienes acceso a esto")

    user = {
        "username": data.username.lower(),
        "email": data.email.lower(),
        "password_hash": security.hash_password(data.password),
        "role": data.role,
        "created_at": datetime.now(timezone.utc),
        "deleted_at": None,
    }
    
    try:
        result = await db.users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(409, "el usuario/email ya esta en uso")

    user_id = str(result.inserted_id)
    logger.info("User registered", extra={"data": {"user_id": user_id}})
    return UserOut(id=user_id, username=user["username"], email=user["email"], role=user["role"])


@router.post("/login")
async def login(data: LoginData, db=Depends(database)) -> TokensOut:
    user = await db.users.find_one({"username": data.username.lower(), "deleted_at": None})

    if user is None:
        password_ok = False
    else:
        password_ok = security.check_password(data.password, user["password_hash"])

    if not password_ok:
        raise HTTPException(401, "usuario o contrase;a invalidas")

    refresh_token = security.create_refresh_token()
    await db.refresh_tokens.insert_one({
        "token_hash": security.hash_token(refresh_token),
        "user_id": user["_id"],
        "expires_at": datetime.now(timezone.utc) + timedelta(days=security.REFRESH_DAYS),
    })
    logger.info("User logged in", extra={"data": {"user_id": str(user["_id"])}})
    return TokensOut(
        access_token=security.create_access_token(user),
        refresh_token=refresh_token,
        expires_in=security.ACCESS_MINUTES * 60,
        role=user["role"],
    )


@router.post("/refresh")
async def refresh(data: RefreshData, db=Depends(database)) -> AccessOut:
    # mongo tarda un poco en borrar los caducados, por eso miramos la fecha
    filters = {
        "token_hash": security.hash_token(data.refresh_token),
        "expires_at": {"$gt": datetime.now(timezone.utc)},
    }
    saved = await db.refresh_tokens.find_one(filters)
    if saved is None:
        raise HTTPException(401, "hay que volver a iniciar sesion")

    user = await db.users.find_one({"_id": saved["user_id"], "deleted_at": None})
    if user is None:
        raise HTTPException(401, "hay que volver a iniciar sesion")
    return AccessOut(
        access_token=security.create_access_token(user),
        expires_in=security.ACCESS_MINUTES * 60,
        role=user["role"],
    )


@router.post("/logout", status_code=204)
async def logout(data: RefreshData, db=Depends(database)):
    result = await db.refresh_tokens.delete_one({"token_hash": security.hash_token(data.refresh_token)})
    if result.deleted_count == 0:
        raise HTTPException(401, "la sesion no existe")
