"""Sessions, principals and authorization. Deny by default; dealer scope enforced server-side."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

from fastapi import Cookie, Depends, Header, Request, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db, utcnow
from app.models import AuditEvent, RoleAssignment, Session, User
from app.modules.identity.security import digest, new_token, safe_equal
from app.shared.errors import AppError, forbidden

STAFF_COOKIE = "tv_session"
PUBLIC_COOKIE = "tv_public"
CSRF_COOKIE = "tv_csrf"
# Separate double-submit cookie for anonymous sessions, so a public page opened in a signed-in browser
# never overwrites the staff CSRF token.
PUBLIC_CSRF_COOKIE = "tv_pcsrf"
CSRF_HEADER = "x-csrf-token"


@dataclass
class Principal:
    user_id: int
    email: str
    display_name: str
    roles: dict[int | None, set[str]] = field(default_factory=dict)  # dealer_id -> roles
    session_id: int = 0
    ui_locale: str = "en-IN"

    def has(self, role: str, dealer_id: int | None = None) -> bool:
        if dealer_id is None:
            return any(role in r for r in self.roles.values())
        return role in self.roles.get(dealer_id, set())

    def dealers_with(self, *roles: str) -> set[int]:
        return {d for d, r in self.roles.items() if d is not None and r & set(roles)}

    @property
    def is_platform_admin(self) -> bool:
        return "platform_admin" in self.roles.get(None, set())

    def require(self, dealer_id: int, *roles: str) -> None:
        if not (self.roles.get(dealer_id, set()) & set(roles)):
            raise forbidden()


def _cookie_kwargs() -> dict:
    s = get_settings()
    return {"httponly": True, "samesite": "lax", "secure": s.secure_cookies, "path": "/"}


async def create_session(db: AsyncSession, response: Response, *, kind: str, user_id: int | None) -> Session:
    s = get_settings()
    token = new_token()
    csrf = new_token(24)
    hours = s.session_hours if kind == "staff" else 12
    sess = Session(token_digest=digest(token), kind=kind, user_id=user_id, csrf_token=csrf,
                   expires_at=utcnow() + timedelta(hours=hours))
    db.add(sess)
    await db.flush()
    response.set_cookie(STAFF_COOKIE if kind == "staff" else PUBLIC_COOKIE, token, max_age=hours * 3600,
                        **_cookie_kwargs())
    # CSRF token is readable by our own JS (double-submit), bound server-side to the session.
    response.set_cookie(CSRF_COOKIE if kind == "staff" else PUBLIC_CSRF_COOKIE, csrf, max_age=hours * 3600, httponly=False, samesite="lax",
                        secure=s.secure_cookies, path="/")
    return sess


async def _load_session(db: AsyncSession, token: str | None, kind: str) -> Session | None:
    if not token:
        return None
    sess = (await db.execute(select(Session).where(Session.token_digest == digest(token),
                                                   Session.kind == kind))).scalar_one_or_none()
    if not sess or sess.revoked_at or sess.expires_at <= utcnow():
        return None
    return sess


def _check_csrf(request: Request, sess: Session, header: str | None) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if not header or not safe_equal(header, sess.csrf_token):
        raise AppError(403, "csrf", "Security check failed. Reload the page and try again.")


async def principal_from_session(db: AsyncSession, sess: Session) -> Principal | None:
    user = await db.get(User, sess.user_id)
    if not user or not user.is_active:
        return None
    rows = (await db.execute(select(RoleAssignment).where(RoleAssignment.user_id == user.id))).scalars().all()
    roles: dict[int | None, set[str]] = {}
    for r in rows:
        roles.setdefault(r.dealer_id, set()).add(r.role)
    return Principal(user_id=user.id, email=user.email, display_name=user.display_name, roles=roles,
                     session_id=sess.id, ui_locale=user.ui_locale)


async def current_principal(
    request: Request, db: AsyncSession = Depends(get_db),
    tv_session: str | None = Cookie(default=None), x_csrf_token: str | None = Header(default=None),
) -> Principal:
    sess = await _load_session(db, tv_session, "staff")
    if not sess:
        raise AppError(401, "unauthenticated", "Please sign in.")
    _check_csrf(request, sess, x_csrf_token)
    p = await principal_from_session(db, sess)
    if not p:
        raise AppError(401, "unauthenticated", "Please sign in.")
    return p


async def optional_principal(
    db: AsyncSession = Depends(get_db), tv_session: str | None = Cookie(default=None),
) -> Principal | None:
    sess = await _load_session(db, tv_session, "staff")
    return await principal_from_session(db, sess) if sess else None


async def public_session(
    request: Request, response: Response, db: AsyncSession = Depends(get_db),
    tv_public: str | None = Cookie(default=None), x_csrf_token: str | None = Header(default=None),
) -> Session:
    """Narrow anonymous session: owns only its own ephemeral personalization. Never grants staff access."""
    sess = await _load_session(db, tv_public, "public")
    if sess is None:
        if request.method not in ("GET", "HEAD"):
            raise AppError(403, "csrf", "Reload the page to start a session.")
        sess = await create_session(db, response, kind="public", user_id=None)
        await db.commit()
        return sess
    _check_csrf(request, sess, x_csrf_token)
    return sess


async def revoke_session(db: AsyncSession, session_id: int) -> None:
    await db.execute(update(Session).where(Session.id == session_id).values(revoked_at=utcnow()))


async def audit(db: AsyncSession, actor: int | None, dealer_id: int | None, action: str, object_type: str,
                object_id: str | int, detail: dict | None = None) -> None:
    db.add(AuditEvent(actor_user_id=actor, dealer_id=dealer_id, action=action, object_type=object_type,
                      object_id=str(object_id), detail=detail))
