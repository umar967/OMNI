"""Local, single-worker sessions. Restarting OMNI invalidates every cookie."""
from hashlib import scrypt
import re
import os
import secrets
from threading import RLock
from time import monotonic

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from Backend.database import engine
from . import storage, signup_mail

router = APIRouter()
sessions = {}
failures = []
lock = RLock()
TTL = 8 * 3600
COOKIE = "omni_session"



def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=1, maxmem=67108864)
    return salt + "." + digest.hex()


def account(connection, name):
    return connection.execute(text("SELECT * FROM accounts WHERE username=:name"), {"name": name}).mappings().first()


def operator_access(request):
    # Caddy overwrites this header on every request to the loopback-only pilot.
    return os.getenv("OMNI_CONTAINER_PILOT") != "1" or request.headers.get("x-omni-operator") == "1"


def identify(request):
    token = request.cookies.get(COOKIE)
    with lock:
        session = sessions.get(token)
        if not session or session[1] <= monotonic():
            sessions.pop(token, None)
            return None
        if session[0]["role"] == "admin" and not operator_access(request):
            return None
        return session[0]


def public(user):
    return {"username": user["username"], "display_name": user["display_name"], "role": user["role"]}


@router.get("/api/auth/session")
def session(request: Request):
    user = identify(request)
    if user:
        data = public(user)
        if os.getenv('OMNI_MCP_LOCAL') == '1' and user['role'] == 'engineer':
            data['mcp'] = True
        return data
    return {"role": None}


def validate_account(name, password, role):
    if role == "engineer" and (not isinstance(name, str) or len(name) > 254 or
            not re.fullmatch(r"[A-Za-z0-9_.+%-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", name)):
        raise HTTPException(400, "Enter a valid email address.")
    if not isinstance(password, str) or not 8 <= len(password) <= 256:
        raise HTTPException(400, "Use a password of 8–256 characters.")


def create(connection, name, password, role, workspace, display_name=None):
    validate_account(name, password, role)
    if workspace:
        connection.execute(text("INSERT INTO workspaces(id) VALUES (:key) ON CONFLICT DO NOTHING"), {"key": workspace})
    connection.execute(text("""INSERT INTO accounts(username,display_name,password_hash,role,workspace,active)
        VALUES (:name,:display,:hash,:role,:workspace,true)"""),
        dict(name=name.lower(), display=display_name or name, hash=password_hash(password), role=role, workspace=workspace))


@router.post("/api/auth/login")
@router.post("/api/auth/signup")
def authenticate(body: dict, request: Request, response: Response):
    mode = request.url.path.split("/")[-1]
    name, password = body.get("username"), body.get("password")
    if not isinstance(name, str) or not isinstance(password, str) or len(password) > 256:
        raise HTTPException(400, "Enter your email or Admin and your password.")
    if mode == "signup":
        validate_account(name, password, "engineer")
        display = body.get("display_name", name.split("@")[0])
        if (not isinstance(display, str) or not 1 <= len(display.strip()) <= 80
                or not display.isprintable() or "@" in display or display.strip().casefold() == "admin"):
            raise HTTPException(400, "Enter a username of 1–80 characters. Email addresses and Admin are reserved.")
        if "code" not in body:
            return signup_mail.request_code(name.lower())
        signup_mail.consume(name.lower(), body["code"])
    with lock:
        failures[:] = [t for t in failures if t > monotonic() - 60]
        if len(failures) >= 10:
            raise HTTPException(429, "Too many attempts. Try again in a minute.")
        failures.append(monotonic())
        try:
            with engine().begin() as connection:
                if mode == "signup":
                    workspace = secrets.token_hex(16)
                    create(connection, name, password, "engineer", workspace, display.strip())
                    storage.seed_workspace(workspace)
                user = account(connection, name.lower())
                if user and user["role"] == "admin" and not operator_access(request):
                    raise HTTPException(401, "Invalid sign-in details or suspended account.")
                stored = user["password_hash"] if user else ""
                candidate = password_hash(password, stored.partition(".")[0])
                if not user or not user["active"] or not secrets.compare_digest(stored, candidate):
                    raise HTTPException(401, "Invalid sign-in details or suspended account.")
        except IntegrityError:
            raise HTTPException(409, "That email is already registered.") from None
        failures.pop()
        sessions.pop(request.cookies.get(COOKIE), None)
        token = secrets.token_urlsafe(32)
        identity = {k:user[k] for k in ("username","display_name","role","workspace")}
        sessions[token] = (identity, monotonic()+TTL)
        response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=request.url.scheme=="https", max_age=TTL)
        return public(identity)


@router.post("/api/auth/logout")
def logout(request: Request, response: Response):
    with lock:
        sessions.pop(request.cookies.get(COOKIE), None)
    response.delete_cookie(COOKIE)
    return {"signed_out": True}


@router.get("/api/admin/overview")
def overview():
    with engine().connect() as connection:
        users = connection.execute(text("SELECT username,display_name,role,active FROM accounts ORDER BY username")).mappings().all()
    return {"users":[dict(u) for u in users], "database":"Online", **storage.statistics()}


@router.post("/api/admin/access")
def access(body: dict):
    name = str(body.get("username","")).lower()
    active = body.get("active")
    if type(active) is not bool:
        raise HTTPException(400, "Choose an account status.")
    with lock, engine().begin() as connection:
        result = connection.execute(text("UPDATE accounts SET active=:active WHERE username=:name AND role='engineer'"),
                                    dict(name=name,active=active))
        if not result.rowcount:
            raise HTTPException(404, "Engineer account unavailable.")
        if not active:
            for token, (user, _) in list(sessions.items()):
                if user["username"] == name:
                    sessions.pop(token)
    return {"active":active}
