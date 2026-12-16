import os
from fastapi import APIRouter, HTTPException, Depends, status
from models.auth_schemas import (
    UserRegister, UserLogin, RefreshTokenRequest, TokenResponse, UserResponse,
    AdminBootstrapRequest, UserRole
)
from auth.security import (
    hash_password, verify_password, create_access_token, create_refresh_token,
    decode_token, revoke_token
)
from auth.store import (
    get_user_by_email, create_user, get_user_by_id, UserRecord
)
from auth.dependencies import get_current_user
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
security_scheme = HTTPBearer(auto_error=False)

ADMIN_BOOTSTRAP_SECRET = os.getenv("ADMIN_BOOTSTRAP_SECRET", "carbontrace_admin_bootstrap_secret_2026")

def build_token_response(user: UserRecord) -> TokenResponse:
    claims = {
        "sub": user.user_id,
        "email": user.email,
        "role": user.role.value,
        "org_id": user.org_id,
        "org_name": user.org_name
    }
    access_token = create_access_token(claims)
    refresh_token = create_refresh_token(claims)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=user.to_user_response()
    )

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegister):
    """
    Registers a new user with default role = Compliance Officer.
    """
    if get_user_by_email(payload.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An account with email '{payload.email}' already exists. Please sign in or use a different email."
        )
    
    hashed_pwd = hash_password(payload.password)
    user = create_user(
        name=payload.name,
        email=payload.email,
        password_hash=hashed_pwd,
        role=UserRole.COMPLIANCE_OFFICER,
        org_name=payload.organization_name
    )
    return build_token_response(user)

@router.post("/login", response_model=TokenResponse)
def login_user(payload: UserLogin):
    """
    Authenticates email and password, returning JWT access & refresh tokens.
    """
    user = get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password. Please verify your credentials and try again.",
            headers={"WWW-Authenticate": "Bearer"}
        )
    return build_token_response(user)

@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest):
    """
    Generates a new access token using a valid refresh token.
    """
    try:
        decoded = decode_token(payload.refresh_token)
        if decoded.get("token_type") != "refresh":
            raise ValueError("Token is not a valid refresh token.")
        
        user_id = decoded.get("sub")
        user = get_user_by_id(user_id)
        if not user:
            raise ValueError("User account associated with this session no longer exists.")
        
        return build_token_response(user)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Session expired or invalid: {str(e)}. Please sign in again."
        )

@router.post("/logout")
def logout_user(credentials: HTTPAuthorizationCredentials = Depends(security_scheme)):
    """
    Invalidates current token on logout.
    """
    if credentials and credentials.credentials:
        revoke_token(credentials.credentials)
    return {"message": "Successfully logged out."}

@router.get("/me", response_model=UserResponse)
def get_current_user_profile(current_user: UserRecord = Depends(get_current_user)):
    """
    Returns current authenticated user profile.
    """
    return current_user.to_user_response()

@router.post("/bootstrap-admin", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def bootstrap_admin(payload: AdminBootstrapRequest):
    """
    Creates an initial Admin account using secret bootstrap key.
    """
    if payload.secret_key != ADMIN_BOOTSTRAP_SECRET:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin bootstrap secret key."
        )
    
    if get_user_by_email(payload.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with email '{payload.email}' already exists."
        )
    
    hashed_pwd = hash_password(payload.password)
    admin_user = create_user(
        name=payload.name,
        email=payload.email,
        password_hash=hashed_pwd,
        role=UserRole.ADMIN,
        org_name=payload.organization_name
    )
    return build_token_response(admin_user)
