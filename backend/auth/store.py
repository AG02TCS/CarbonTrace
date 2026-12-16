import time
import uuid
from typing import Dict, List, Optional, Any
from pydantic import BaseModel
from models.auth_schemas import UserRole, UserResponse
from database import (
    UsersDbFacade, OrgsDbFacade,
    db_get_user_by_email, db_get_user_by_id, db_save_user, db_delete_user, db_list_users,
    db_get_org_by_id, db_get_org_by_name, db_save_org, db_list_orgs
)

def parse_user_role(role_val: Any) -> UserRole:
    """Safely converts string or enum to UserRole, handling spacing/underscore variations."""
    if isinstance(role_val, UserRole):
        return role_val
    clean = str(role_val).strip()
    if clean.lower() in ("compliance_officer", "compliance officer"):
        return UserRole.COMPLIANCE_OFFICER
    if clean.lower() in ("admin",):
        return UserRole.ADMIN
    return UserRole(role_val)

class UserRecord(BaseModel):
    user_id: str
    name: str
    email: str
    password_hash: str
    role: UserRole
    org_id: str
    org_name: str
    created_at: str

    def to_user_response(self) -> UserResponse:
        return UserResponse(
            user_id=self.user_id,
            name=self.name,
            email=self.email,
            role=self.role,
            org_id=self.org_id,
            org_name=self.org_name,
            created_at=self.created_at
        )

class OrgRecord(BaseModel):
    org_id: str
    org_name: str
    created_at: str

# SQLite-backed persistent dict facades (maintains 100% compatibility with existing routes and tests)
users_db = UsersDbFacade()
orgs_db = OrgsDbFacade()

def get_user_by_email(email: str) -> Optional[UserRecord]:
    email_clean = email.strip().lower()
    data = db_get_user_by_email(email_clean)
    if data:
        return UserRecord(
            user_id=data["user_id"],
            name=data["name"],
            email=data["email"],
            password_hash=data["password_hash"],
            role=parse_user_role(data["role"]),
            org_id=data["org_id"],
            org_name=data["org_name"],
            created_at=data["created_at"]
        )
    return None

def get_user_by_id(user_id: str) -> Optional[UserRecord]:
    data = db_get_user_by_id(user_id)
    if data:
        return UserRecord(
            user_id=data["user_id"],
            name=data["name"],
            email=data["email"],
            password_hash=data["password_hash"],
            role=parse_user_role(data["role"]),
            org_id=data["org_id"],
            org_name=data["org_name"],
            created_at=data["created_at"]
        )
    return None

def get_or_create_org(org_name: str) -> OrgRecord:
    clean_name = org_name.strip()
    existing = db_get_org_by_name(clean_name)
    if existing:
        return OrgRecord(**existing)
    
    org_id = f"org_{int(time.time()*1000)}_{uuid.uuid4().hex[:6]}"
    now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    new_org_data = db_save_org(org_id, clean_name, now_str)
    return OrgRecord(**new_org_data)

def create_user(
    name: str,
    email: str,
    password_hash: str,
    role: UserRole = UserRole.COMPLIANCE_OFFICER,
    org_name: str = "Default Organization",
    org_id: Optional[str] = None
) -> UserRecord:
    email_clean = email.strip().lower()
    if get_user_by_email(email_clean):
        raise ValueError(f"User with email '{email_clean}' already exists.")

    if org_id:
        existing_org = db_get_org_by_id(org_id)
        if existing_org:
            org = OrgRecord(**existing_org)
        else:
            org = get_or_create_org(org_name)
    else:
        org = get_or_create_org(org_name)

    user_id = f"usr_{int(time.time()*1000)}_{uuid.uuid4().hex[:6]}"
    now_str = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    user_data = {
        "user_id": user_id,
        "name": name.strip(),
        "email": email_clean,
        "password_hash": password_hash,
        "role": role,
        "org_id": org.org_id,
        "org_name": org.org_name,
        "created_at": now_str
    }
    db_save_user(user_data)
    return UserRecord(**user_data)

def update_user_role(user_id: str, new_role: UserRole) -> UserRecord:
    user = get_user_by_id(user_id)
    if not user:
        raise ValueError(f"User '{user_id}' not found.")
    
    updated_user = UserRecord(
        user_id=user.user_id,
        name=user.name,
        email=user.email,
        password_hash=user.password_hash,
        role=new_role,
        org_id=user.org_id,
        org_name=user.org_name,
        created_at=user.created_at
    )
    db_save_user({
        "user_id": updated_user.user_id,
        "name": updated_user.name,
        "email": updated_user.email,
        "password_hash": updated_user.password_hash,
        "role": updated_user.role,
        "org_id": updated_user.org_id,
        "org_name": updated_user.org_name,
        "created_at": updated_user.created_at
    })
    return updated_user

def delete_user(user_id: str) -> bool:
    return db_delete_user(user_id)

def list_all_users() -> List[UserRecord]:
    rows = db_list_users()
    return [
        UserRecord(
            user_id=r["user_id"],
            name=r["name"],
            email=r["email"],
            password_hash=r["password_hash"],
            role=parse_user_role(r["role"]),
            org_id=r["org_id"],
            org_name=r["org_name"],
            created_at=r["created_at"]
        ) for r in rows
    ]

def list_all_orgs() -> List[OrgRecord]:
    rows = db_list_orgs()
    return [OrgRecord(**r) for r in rows]
