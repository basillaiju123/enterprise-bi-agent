"""Supabase JWT authentication and trusted role extraction."""
import os
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient


_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    role: str


@lru_cache(maxsize=1)
def _jwks_client() -> PyJWKClient:
    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    if not supabase_url:
        raise RuntimeError("SUPABASE_URL is not configured")
    return PyJWKClient(f"{supabase_url}/auth/v1/.well-known/jwks.json")


def _decode_supabase_token(token: str) -> dict:
    issuer_base = os.getenv("SUPABASE_URL", "").rstrip("/")
    if not issuer_base:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured on this service.",
        )
    issuer = f"{issuer_base}/auth/v1"
    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")
        if algorithm == "HS256":
            secret = os.getenv("SUPABASE_JWT_SECRET", "")
            if not secret:
                raise RuntimeError("SUPABASE_JWT_SECRET is not configured for HS256 tokens")
            key = secret
            algorithms = ["HS256"]
        elif algorithm in ("ES256", "RS256"):
            key = _jwks_client().get_signing_key_from_jwt(token).key
            algorithms = [algorithm]
        else:
            raise jwt.InvalidAlgorithmError("Unsupported Supabase JWT algorithm")

        return jwt.decode(
            token,
            key,
            algorithms=algorithms,
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A Supabase access token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = _decode_supabase_token(credentials.credentials)
    user_id = claims.get("sub")
    if not isinstance(user_id, str) or not user_id:
        raise HTTPException(status_code=401, detail="Invalid user identity in access token.")

    # app_metadata is managed by trusted Supabase administrators. Never read
    # role from user_metadata or request JSON because users can edit those.
    app_metadata = claims.get("app_metadata") or {}
    role = app_metadata.get("role", "viewer")
    if role not in {"admin", "analyst", "viewer"}:
        role = "viewer"
    return AuthenticatedUser(user_id=user_id, role=role)
