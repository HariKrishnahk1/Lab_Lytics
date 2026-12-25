"""Authentication routes: register, login (rate-limited + lockout), refresh, logout, profile."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
import jwt
from sqlalchemy.orm import Session, joinedload

from app.core.audit import write_audit_log
from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.encryption import decrypt_text, encrypt_text
from app.core.safety import MEDICAL_DISCLAIMER
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.db.models import RefreshToken, Role, User
from app.db.session import get_db
from app.schemas.api_schemas import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserSummary,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=decrypt_text(user.full_name_enc) or "",
        role=user.role.name if user.role else "USER",
        is_active=user.is_active,
        email_verified=user.email_verified,
        preferred_language=user.preferred_language,
        created_at=user.created_at,
    )


def _issue_tokens(db: Session, user: User) -> tuple[str, str]:
    role_name = user.role.name if user.role else "USER"
    access = create_access_token(user.id, role_name, user.email)
    refresh, refresh_hash, expires_at = create_refresh_token(user.id, role_name)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=expires_at,
            revoked=False,
        )
    )
    return access, refresh


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )
    user_role = db.query(Role).filter(Role.name == "USER").first()
    if user_role is None:
        user_role = Role(name="USER", description="Standard user role")
        db.add(user_role)
        db.flush()

    user = User(
        email=email,
        full_name_enc=encrypt_text(payload.full_name.strip()),
        password_hash=hash_password(payload.password),
        role_id=user_role.id,
        is_active=True,
        email_verified=False,  # scaffolded for optional email verification flow
        preferred_language=payload.preferred_language if payload.preferred_language in {"en", "ta"} else "en",
    )
    db.add(user)
    db.flush()
    db.refresh(user)
    user.role = user_role

    access, refresh = _issue_tokens(db, user)
    write_audit_log(
        db,
        action="USER_REGISTERED",
        resource_type="user",
        actor=user,
        actor_role="USER",
        resource_id=user.id,
        target_user_id=user.id,
        request=request,
    )
    db.commit()
    return AuthResponse(access_token=access, refresh_token=refresh, user=_to_user_summary(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.lower().strip()
    user = db.query(User).options(joinedload(User.role)).filter(User.email == email).first()
    now = datetime.now(timezone.utc)

    if user is None:
        write_audit_log(
            db,
            action="LOGIN_FAILED",
            resource_type="auth",
            actor_role="ANONYMOUS",
            reason="Unknown account",
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Please contact an administrator.",
        )

    locked_until = user.locked_until
    if locked_until is not None and locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    if locked_until is not None and locked_until > now:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked due to repeated failed sign-in attempts. Please try again later.",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.ACCOUNT_LOCKOUT_MINUTES)
            action = "ACCOUNT_LOCKED"
        else:
            action = "LOGIN_FAILED"
        write_audit_log(
            db,
            action=action,
            resource_type="auth",
            actor=user,
            resource_id=user.id,
            target_user_id=user.id,
            request=request,
            metadata={"failed_attempts": user.failed_login_attempts},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    access, refresh = _issue_tokens(db, user)
    write_audit_log(
        db,
        action="LOGIN_SUCCESS",
        resource_type="auth",
        actor=user,
        resource_id=user.id,
        target_user_id=user.id,
        request=request,
    )
    db.commit()
    return AuthResponse(access_token=access, refresh_token=refresh, user=_to_user_summary(user))


@router.post("/refresh", response_model=AuthResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.") from exc

    t_hash = hash_token(payload.refresh_token)
    stored = db.query(RefreshToken).filter(RefreshToken.token_hash == t_hash).first()
    now = datetime.now(timezone.utc)
    if stored is None or stored.revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token is revoked or unknown.")

    expires = stored.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired.")

    user = db.query(User).options(joinedload(User.role)).filter(User.id == decoded.get("sub")).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive or not found.")

    # Rotate refresh token
    stored.revoked = True
    access, new_refresh = _issue_tokens(db, user)
    db.commit()
    return AuthResponse(access_token=access, refresh_token=new_refresh, user=_to_user_summary(user))


@router.post("/logout")
def logout(
    payload: LogoutRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.refresh_token:
        t_hash = hash_token(payload.refresh_token)
        stored = db.query(RefreshToken).filter(
            RefreshToken.token_hash == t_hash, RefreshToken.user_id == current_user.id
        ).first()
        if stored:
            stored.revoked = True
    write_audit_log(
        db,
        action="LOGOUT",
        resource_type="auth",
        actor=current_user,
        resource_id=current_user.id,
        request=request,
    )
    db.commit()
    return {"message": "Signed out successfully.", "disclaimer": MEDICAL_DISCLAIMER}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {"user": _to_user_summary(current_user), "disclaimer": MEDICAL_DISCLAIMER}


@router.put("/me")
def update_profile(
    payload: UpdateProfileRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.full_name is not None:
        current_user.full_name_enc = encrypt_text(payload.full_name.strip())
    if payload.preferred_language is not None and payload.preferred_language in {"en", "ta"}:
        current_user.preferred_language = payload.preferred_language
    write_audit_log(
        db,
        action="PROFILE_UPDATED",
        resource_type="user",
        actor=current_user,
        resource_id=current_user.id,
        target_user_id=current_user.id,
        request=request,
    )
    db.commit()
    db.refresh(current_user)
    return {"user": _to_user_summary(current_user), "disclaimer": MEDICAL_DISCLAIMER}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    # Revoke existing refresh tokens after password change
    db.query(RefreshToken).filter(RefreshToken.user_id == current_user.id).update({"revoked": True})
    write_audit_log(
        db,
        action="PASSWORD_CHANGED",
        resource_type="user",
        actor=current_user,
        resource_id=current_user.id,
        target_user_id=current_user.id,
        request=request,
    )
    db.commit()
    return {"message": "Password updated successfully.", "disclaimer": MEDICAL_DISCLAIMER}
