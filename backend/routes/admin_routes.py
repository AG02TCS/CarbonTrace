from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from models.auth_schemas import (
    UserRole, UserResponse, PromoteUserRequest, CreateUserByAdminRequest,
    AdminStatsResponse, OrgSummary
)
from auth.security import hash_password
from auth.store import (
    list_all_users, list_all_orgs, create_user, update_user_role,
    get_user_by_email, get_user_by_id, delete_user, UserRecord
)
from auth.dependencies import require_role

router = APIRouter(prefix="/api/admin", tags=["Admin Management"])
admin_only = require_role([UserRole.ADMIN])

@router.get("/users", response_model=List[UserResponse])
def get_all_users(admin_user: UserRecord = Depends(admin_only)):
    """
    Lists all registered users across all organizations (Admin only).
    """
    users = list_all_users()
    return [u.to_user_response() for u in users]

@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user_by_admin(
    payload: CreateUserByAdminRequest,
    admin_user: UserRecord = Depends(admin_only)
):
    """
    Creates a new user with explicit role assignment (Admin only).
    """
    if get_user_by_email(payload.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot create user: An account with email '{payload.email}' already exists. Please choose a different email."
        )
    
    org_name = payload.organization_name or admin_user.org_name
    hashed_pwd = hash_password(payload.password)
    new_user = create_user(
        name=payload.name,
        email=payload.email,
        password_hash=hashed_pwd,
        role=payload.role,
        org_name=org_name,
        org_id=payload.org_id
    )
    return new_user.to_user_response()

@router.put("/users/{user_id}/role", response_model=UserResponse)
def promote_demote_user_role(
    user_id: str,
    payload: PromoteUserRequest,
    admin_user: UserRecord = Depends(admin_only)
):
    """
    Promotes or demotes a user's role (Admin only).
    """
    target_user = get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target user not found (ID: '{user_id}'). The user may have been deleted or the ID is invalid."
        )
    
    updated = update_user_role(user_id, payload.new_role)
    return updated.to_user_response()

@router.delete("/users/{user_id}", status_code=status.HTTP_200_OK)
def delete_user_by_admin(
    user_id: str,
    admin_user: UserRecord = Depends(admin_only)
):
    """
    Deletes a user account from the system (Admin only).
    Prevents an administrator from deleting their own active account.
    """
    if user_id == admin_user.user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own active administrator account. Another admin must perform this action if needed."
        )
    
    target_user = get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target user not found (ID: '{user_id}'). The user may have already been deleted."
        )
    
    delete_user(user_id)
    return {
        "message": f"User '{target_user.name}' ({target_user.email}) was successfully deleted.",
        "user_id": user_id
    }

@router.get("/stats", response_model=AdminStatsResponse)
def get_admin_system_stats(
    admin_user: UserRecord = Depends(admin_only)
):
    """
    Returns system-wide organization and user metrics (Admin only).
    Import packages_db lazily from main to prevent circular imports.
    """
    from main import packages_db
    
    all_users = list_all_users()
    all_orgs = list_all_orgs()
    
    # Calculate user count and package count per org
    user_counts = {}
    for u in all_users:
        user_counts[u.org_id] = user_counts.get(u.org_id, 0) + 1
        
    pkg_counts = {}
    for pkg in packages_db.values():
        org_id = getattr(pkg, "org_id", "default_org")
        pkg_counts[org_id] = pkg_counts.get(org_id, 0) + 1
        
    org_summaries = []
    for org in all_orgs:
        org_summaries.append(OrgSummary(
            org_id=org.org_id,
            org_name=org.org_name,
            user_count=user_counts.get(org.org_id, 0),
            package_count=pkg_counts.get(org.org_id, 0)
        ))
        
    return AdminStatsResponse(
        total_users=len(all_users),
        total_organizations=len(all_orgs),
        total_packages=len(packages_db),
        organizations=org_summaries
    )
