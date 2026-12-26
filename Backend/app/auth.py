"""Local, single-worker sessions. Restarting OMNI invalidates every cookie."""
from hashlib import scrypt
import re
import secrets
from threading import RLock
from time import monotonic

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from Backend.database import CONFIG, engine
from . import storage

router = APIRouter()
sessions = {}
failures = []
lock = RLock()
TTL = 8 * 3600
COOKIE = "omni_session"
SETUP = CONFIG / "setup-code"


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=1, maxmem=67108864)
    return salt + "." + digest.hex()


def account(connection, name):
    return connection.execute(text("SELECT * FROM accounts WHERE username=:name"), {"name": name}).mappings().first()


def identify(request):
    token = request.cookies.get(COOKIE)
    with lock:
        session = sessions.get(token)
        if not session or session[1] <= monotonic():
            sessions.pop(token, None)
            return None
        return session[0]


def public(user):
    return {"username": user["display_name"], "role": user["role"]}


@router.get("/api/auth/session")
def session(request: Request):
    user = identify(request)
    if user:
        return public(user)
    with engine().connect() as connection:
        return {"setup": not account(connection, "admin")}


def create(connection, name, password, role, workspace):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_.@-]{3,64}", name):
        raise HTTPException(400, "Use 3–64 letters, digits or . _ @ - for the username.")
    if not isinstance(password, str) or not 12 <= len(password) <= 256:
        raise HTTPException(400, "Use a password of 12–256 characters.")
    connection.execute(text("""INSERT INTO accounts(username,display_name,password_hash,role,workspace,active)
        VALUES (:name,:display,:hash,:role,:workspace,true)"""),
        dict(name=name.lower(), display=name, hash=password_hash(password), role=role, workspace=workspace))


@router.post("/api/auth/login")
@router.post("/api/auth/signup")
@router.post("/api/auth/setup")
def authenticate(body: dict, request: Request, response: Response):
    mode = request.url.path.split("/")[-1]
    name, password = body.get("username"), body.get("password")
    if not isinstance(name, str) or not isinstance(password, str) or len(password) > 256:
        raise HTTPException(400, "Enter a username and password.")
    with lock:
        failures[:] = [t for t in failures if t > monotonic() - 60]
        if len(failures) >= 10:
            raise HTTPException(429, "Too many attempts. Try again in a minute.")
        failures.append(monotonic())
        try:
            with engine().begin() as connection:
                admin = account(connection, "admin")
                if mode == "setup":
                    if admin or not SETUP.is_file() or not secrets.compare_digest(
                            str(body.get("code","")).encode(), SETUP.read_bytes().strip()):
                        raise HTTPException(403, "Setup unavailable or code incorrect.")
                    create(connection, "Admin", body.get("admin_password"), "admin", None)
                    create(connection, name, password, "engineer", "legacy")
                    name, password = "Admin", body["admin_password"]
                elif mode == "signup":
                    if not admin:
                        raise HTTPException(403, "Complete local setup first.")
                    workspace = secrets.token_hex(16)
                    create(connection, name, password, "engineer", workspace)
                    storage.seed_workspace(workspace)
                user = account(connection, name.lower())
                stored = user["password_hash"] if user else ""
                candidate = password_hash(password, stored.partition(".")[0])
                if not user or not user["active"] or not secrets.compare_digest(stored, candidate):
                    raise HTTPException(401, "Invalid username or password, or account suspended.")
        except IntegrityError:
            raise HTTPException(409, "That username is already taken.") from None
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
        users = connection.execute(text("SELECT display_name,role,active FROM accounts ORDER BY username")).mappings().all()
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
