from datetime import datetime, timezone
from typing import Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from app import security
from app.auth import UserOut, current_user, database, only_admin

router = APIRouter(prefix="/users", tags=["users"])


class UserChanges(BaseModel):
    username: str | None = Field(None, min_length=3, max_length=30, pattern="^[A-Za-z0-9_]+$")
    email: EmailStr | None = None
    password: str | None = Field(None, min_length=8, max_length=128)


class RoleChange(BaseModel):
    role: Literal["user", "admin"]


def to_out(user):
    return UserOut(id=str(user["_id"]), username=user["username"], email=user["email"], role=user["role"])


async def find_user(user_id, db):
    user = None
    if ObjectId.is_valid(user_id):
        user = await db.users.find_one({"_id": ObjectId(user_id), "deleted_at": None})
    if user is None:
        raise HTTPException(404, "el usuario no existe")
    return user


def check_access(user_id, current):
    # cada uno lo suyo, el admin todo
    if current["role"] != "admin" and str(current["_id"]) != user_id:
        raise HTTPException(403, "no tienes acceso a este usuario")


@router.get("", dependencies=[Depends(only_admin)])
async def list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    role: Literal["user", "admin"] | None = None,
    db=Depends(database),
):
    filters = {"deleted_at": None}
    if role:
        filters["role"] = role

    total = await db.users.count_documents(filters)
    users = []
    async for user in db.users.find(filters).sort("username", 1).skip((page - 1) * limit).limit(limit):
        users.append(to_out(user))
    return {"page": page, "limit": limit, "total": total, "users": users}


@router.get("/{user_id}")
async def get_user(user_id: str, current=Depends(current_user), db=Depends(database)) -> UserOut:
    check_access(user_id, current)
    return to_out(await find_user(user_id, db))


@router.put("/{user_id}")
async def update_user(
    user_id: str, data: UserChanges, current=Depends(current_user), db=Depends(database)
) -> UserOut:
    check_access(user_id, current)
    user = await find_user(user_id, db)

    # solo cambiamos lo que nos mandan
    changes = {}
    if data.username:
        changes["username"] = data.username.lower()
    if data.email:
        changes["email"] = data.email.lower()
    if data.password:
        changes["password_hash"] = security.hash_password(data.password)
    if not changes:
        raise HTTPException(400, "no hay nada que cambiar")

    try:
        await db.users.update_one({"_id": user["_id"]}, {"$set": changes})
    except DuplicateKeyError:
        raise HTTPException(409, "el usuario/email ya esta en uso")

    if data.password:
        # con la contraseña nueva hay que volver a entrar
        await db.refresh_tokens.delete_many({"user_id": user["_id"]})
    user.update(changes)
    return to_out(user)


@router.delete("/{user_id}", status_code=204)
async def delete_user(user_id: str, current=Depends(current_user), db=Depends(database)):
    check_access(user_id, current)
    user = await find_user(user_id, db)
    # no se borra de verdad, solo se marca
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"deleted_at": datetime.now(timezone.utc)}})
    await db.refresh_tokens.delete_many({"user_id": user["_id"]})


@router.put("/{user_id}/role", dependencies=[Depends(only_admin)])
async def change_role(user_id: str, data: RoleChange, db=Depends(database)) -> UserOut:
    user = await find_user(user_id, db)
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"role": data.role}})
    user["role"] = data.role
    return to_out(user)
