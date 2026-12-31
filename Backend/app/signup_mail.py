"""Single-worker, short-lived inbox challenges. Never persist or return codes."""
from email.message import EmailMessage
from pathlib import Path
from threading import Lock
from time import monotonic
import hashlib
import os
import secrets
import smtplib
import ssl

from fastapi import HTTPException

pending = {}
sent = []
lock = Lock()


def deliver(address, code):
    host = os.getenv("OMNI_SMTP_HOST")
    username = os.getenv("OMNI_SMTP_USER")
    sender = os.getenv("OMNI_SMTP_FROM") or username
    secret = os.getenv("OMNI_SMTP_PASSWORD_FILE")
    password = (Path(secret).read_text(encoding="utf-8").rstrip("\r\n")
                if secret else os.getenv("OMNI_SMTP_PASSWORD"))
    if not all((host, username, sender, password)):
        raise HTTPException(503, "Email verification is not configured. Ask the OMNI administrator to set up SMTP.")
    message = EmailMessage()
    message["From"], message["To"] = sender, address
    message["Subject"] = "Verify your OMNI email"
    message.set_content(f"Your OMNI signup code is {code}. It expires in 10 minutes. "
                        "Do not share it. Ignore this email if you did not request it.")
    port = int(os.getenv("OMNI_SMTP_PORT", "465"))
    tls = ssl.create_default_context()
    client = (smtplib.SMTP_SSL(host, port, timeout=10, context=tls) if port == 465
              else smtplib.SMTP(host, port, timeout=10))
    with client:
        if port != 465:
            client.starttls(context=tls)
        client.login(username, password)
        client.send_message(message)


def request_code(address):
    with lock:
        now = monotonic()
        for key, (_, created, _) in list(pending.items()):
            if now - created >= 600:
                del pending[key]
        sent[:] = [t for t in sent if now - t < 86400]
        if len(sent) >= 100:
            raise HTTPException(429, "Daily pilot email limit reached. Try again tomorrow.")
        if sum(now - t < 60 for t in sent) >= 10 or (address in pending and now - pending[address][1] < 60):
            raise HTTPException(429, "Wait a minute before requesting another code.")
        sent.append(now)
        code = f"{secrets.randbelow(1000000):06d}"
        entry = (None, now, 0)
        pending[address] = entry
    try:
        deliver(address, code)
    except Exception as error:
        with lock:
            if pending.get(address) == entry:
                del pending[address]
        if isinstance(error, HTTPException):
            raise
        raise HTTPException(503, "Could not send the verification email. Check the address or contact the administrator.") from None
    with lock:
        if pending.get(address) == entry:
            pending[address] = (hashlib.sha256(code.encode()).digest(), now, 5)
    return {"verification_required": True}


def consume(address, code):
    with lock:
        if address in pending:
            digest, created, left = pending[address]
            if monotonic() - created < 600 and left > 0:
                pending[address] = (digest, created, left - 1)
                if (isinstance(code, str) and len(code) == 6 and
                        secrets.compare_digest(hashlib.sha256(code.encode()).digest(), digest)):
                    del pending[address]
                    return
    raise HTTPException(400, "Invalid or expired verification code. Check your inbox or request another code.")
