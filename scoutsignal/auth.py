import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from time import time

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from scoutsignal.models import DEMO_WORKSPACE, User, UserSession, Workspace, WorkspaceMembership

COOKIE = "scoutsignal_session"


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=3, maxmem=64 * 1024 * 1024
    )
    return f"{salt}:{key.hex()}"


def csrf_token(token: str) -> str:
    return hmac.digest(token.encode(), b"scoutsignal csrf v1", "sha256").hex()


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class Registration(Credentials):
    password: str = Field(min_length=12, max_length=256)
    workspace_name: str = Field(min_length=1, max_length=120)


@dataclass(frozen=True)
class Principal:
    workspace_id: str
    workspace_name: str
    role: str
    user_id: str | None = None
    email: str | None = None
    csrf: str | None = None


def install_auth(app, sessions, settings):
    def authenticated(request: Request) -> Principal:
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get(
            "sec-fetch-site"
        ) in ("cross-site", "same-site"):
            raise HTTPException(403, "Cross-origin mutations are forbidden.")
        if settings.auth_mode == "demo":
            return Principal(DEMO_WORKSPACE, "Demo workspace", "owner")
        token = request.cookies.get(COOKIE, "")
        with sessions() as session:
            row = session.execute(
                select(UserSession, User, Workspace, WorkspaceMembership)
                .join(User, User.id == UserSession.user_id)
                .join(Workspace, Workspace.id == UserSession.workspace_id)
                .join(
                    WorkspaceMembership,
                    (WorkspaceMembership.user_id == User.id)
                    & (WorkspaceMembership.workspace_id == Workspace.id),
                )
                .where(
                    UserSession.token_hash == digest(token), UserSession.expires_at > int(time())
                )
            ).one_or_none()
        if row is None:
            raise HTTPException(401, "Sign in to continue.")
        _, user, workspace, membership = row
        csrf = csrf_token(token)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if not hmac.compare_digest(
                request.headers.get("x-csrf-token", "").encode(), csrf.encode()
            ):
                raise HTTPException(403, "Invalid CSRF token.")
        return Principal(workspace.id, workspace.name, membership.role, user.id, user.email, csrf)

    def issue(session, request, response, user_id, workspace_id):
        old_token = request.cookies.get(COOKIE)
        if old_token:
            previous = session.get(UserSession, digest(old_token))
            if previous:
                session.delete(previous)
        token = secrets.token_urlsafe(32)
        lifetime = settings.session_hours * 3600
        session.add(
            UserSession(
                token_hash=digest(token),
                user_id=user_id,
                workspace_id=workspace_id,
                expires_at=int(time()) + lifetime,
            )
        )
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            samesite="lax",
            secure=settings.environment == "production",
            max_age=lifetime,
        )
        response.headers["Cache-Control"] = "no-store"

    def auth_enabled(request):
        if settings.auth_mode != "authenticated":
            raise HTTPException(404, "Accounts are disabled in demo mode.")
        if request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
            raise HTTPException(403, "Cross-site authentication is forbidden.")

    @app.post("/api/auth/register", status_code=201)
    def register(data: Registration, request: Request, response: Response):
        auth_enabled(request)
        hashed = password_hash(data.password)
        with sessions.begin() as session:
            user = User(email=data.email, password_hash=hashed)
            workspace = Workspace(name=data.workspace_name)
            session.add_all([user, workspace])
            session.flush()
            session.add(
                WorkspaceMembership(user_id=user.id, workspace_id=workspace.id, role="owner")
            )
            issue(session, request, response, user.id, workspace.id)
        return {"ok": True}

    @app.post("/api/auth/login")
    def login(data: Credentials, request: Request, response: Response):
        auth_enabled(request)
        with sessions.begin() as session:
            user = session.scalar(select(User).where(User.email == data.email))
            stored = user.password_hash if user else ""
            salt = stored.partition(":")[0] or "0" * 32
            if not hmac.compare_digest(password_hash(data.password, salt), stored):
                raise HTTPException(401, "Invalid email or password.")
            workspace_id = session.scalar(
                select(WorkspaceMembership.workspace_id)
                .where(WorkspaceMembership.user_id == user.id)
                .order_by(WorkspaceMembership.workspace_id)
                .limit(1)
            )
            if not workspace_id:
                raise HTTPException(403, "No workspace membership.")
            issue(session, request, response, user.id, workspace_id)
        return {"ok": True}

    @app.get("/api/auth/me")
    def me(request: Request, response: Response) -> Principal:
        response.headers["Cache-Control"] = "no-store"
        return authenticated(request)

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response):
        auth_enabled(request)
        authenticated(request)
        with sessions.begin() as session:
            record = session.get(UserSession, digest(request.cookies[COOKIE]))
            if record:
                session.delete(record)
        response.delete_cookie(
            COOKIE, httponly=True, samesite="lax", secure=settings.environment == "production"
        )
        return {"ok": True}

    return authenticated
