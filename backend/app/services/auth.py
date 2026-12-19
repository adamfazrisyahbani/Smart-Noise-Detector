"""Layanan autentikasi JWT dan kontrol akses berbasis peran (admin/viewer)."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Menghasilkan hash bcrypt yang aman untuk password pengguna."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Memverifikasi password teks biasa terhadap hash bcrypt tersimpan."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _require_jwt_secret(settings: Settings) -> str:
    """Memastikan JWT_SECRET_KEY terisi dan bukan nilai placeholder."""
    secret = settings.jwt_secret_key.strip()
    if not secret or secret.startswith("CHANGE_ME"):
        raise RuntimeError(
            "JWT_SECRET_KEY belum dikonfigurasi dengan benar di environment variable."
        )
    return secret


def create_access_token(user: User, settings: Settings | None = None) -> str:
    """Membuat token JWT akses dengan klaim username (sub) dan peran (role)."""
    cfg = settings or get_settings()
    secret = _require_jwt_secret(cfg)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=cfg.jwt_access_token_expire_minutes)
    payload = {
        "sub": user.username,
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=cfg.jwt_algorithm)


def decode_access_token(token: str, settings: Settings | None = None) -> dict:
    """Mendekode dan memverifikasi tanda tangan serta masa berlaku token JWT."""
    cfg = settings or get_settings()
    secret = _require_jwt_secret(cfg)
    return jwt.decode(token, secret, algorithms=[cfg.jwt_algorithm])


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Mengambil objek User aktif dari header Authorization Bearer JWT."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Autentikasi diperlukan atau token tidak valid.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized

    try:
        payload = decode_access_token(credentials.credentials, settings=settings)
    except (InvalidTokenError, RuntimeError):
        raise unauthorized

    username = payload.get("sub")
    if not username or not isinstance(username, str):
        raise unauthorized

    user = db.scalar(select(User).where(User.username == username))
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_viewer(current_user: User = Depends(get_current_user)) -> User:
    """Memastikan pengguna memiliki peran viewer atau admin."""
    if current_user.role not in {"viewer", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Peran pengguna tidak memiliki izin akses baca.",
        )
    return current_user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Memastikan pengguna memiliki peran admin untuk operasi perubahan konfigurasi."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak: hanya admin yang diizinkan mengubah konfigurasi.",
        )
    return current_user
