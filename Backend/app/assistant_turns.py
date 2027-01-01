"""Bounded, in-memory rendezvous between the local browser worker and its consenting client."""
import hashlib
import json
import threading
import time

from fastapi import HTTPException

from Backend.agents.reasoning import ModelRequestError, Purpose, Reply

_active = {}
_lock = threading.Lock()


def find(workspace, run, owner):
    with _lock:
        channel = _active.get((workspace, run))
    if not channel or channel.owner != owner:
        raise HTTPException(404, "No active assistant session.")
    return channel


def cancel(workspace, run):
    with _lock:
        channel = _active.get((workspace, run))
    if channel:
        channel.close()


class Assistant:
    name = "assistant"

    def __init__(self, owner, authorized, timeout=90):
        self.owner = owner
        self.authorized = authorized
        self.timeout = timeout
        self.changed = threading.Condition()
        self.number = 0
        self.pending = self.answer = self.slot = None
        self.accepted = {}
        self.closed = False

    def bind(self, workspace, run):
        self.slot = (workspace, run)
        with _lock:
            _active[self.slot] = self

    def close(self):
        with _lock:
            if _active.get(self.slot) is self:
                del _active[self.slot]
        with self.changed:
            self.closed = True
            self.pending = None
            self.changed.notify_all()

    def model(self):
        return "connected-assistant"

    def read(self):
        with self.changed:
            return self.pending

    def submit(self, number, data):
        encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        if len(encoded) > 16384:
            raise HTTPException(413, "Reply too large.")
        digest = hashlib.sha256(encoded).digest()
        with self.changed:
            if self.closed:
                raise HTTPException(410, "Session closed.")
            if self.accepted.get(number) != digest:
                if number != self.number or self.pending is None:
                    raise HTTPException(409, "Stale or conflicting turn.")
                self.accepted[number] = digest
                self.answer, self.pending = data, None
                self.changed.notify_all()
            return {"accepted": number}

    def respond(self, turn):
        if turn.purpose not in (Purpose.DECISION, Purpose.FEEDBACK):
            raise ModelRequestError("Unsupported assistant turn.", kind="unsupported")
        deadline = time.monotonic() + self.timeout
        with self.changed:
            self.number += 1
            self.answer = None
            self.pending = dict(number=self.number, purpose=turn.purpose.value,
                                prompt=turn.prompt, schema=turn.schema, version=turn.version)
        while True:
            # Never hold the turn condition while acquiring an OAuth/session lock.
            allowed = self.authorized()
            with self.changed:
                remaining = deadline - time.monotonic()
                if self.closed or not allowed or remaining <= 0:
                    self.pending = None
                    raise ModelRequestError("Assistant session expired or stopped.", kind="timeout")
                if self.answer is not None:
                    return Reply(self.answer)
                self.changed.wait(min(remaining, 1))
