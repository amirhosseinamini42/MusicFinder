"""Audit events and sinks for Agent Core.

Privacy contract: events must not contain user message text, tool results or raw
tool arguments. Tool arguments may be represented by a one-way SHA-256 digest.

Failure contract: AuditSink.record failures propagate to the caller. Agent Core
uses fail-closed semantics: it does not continue an operation when its required
audit write fails. Sinks must not silently swallow persistence failures.
"""
import hashlib
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import List, Protocol

from agent_core.core.json_utils import strict_json_dumps


@dataclass(frozen=True)
class AuditEvent:
    run_id: str
    event: str
    principal_id: str
    role: str
    data: dict = field(default_factory=dict)
    ts: float = field(default_factory=time.time)


class AuditSink(Protocol):
    """A sink must persist or accept an event, or raise an exception.

    Implementations must not silently discard failed writes. Exceptions are
    intentionally allowed to propagate so callers can enforce fail-closed
    behavior.
    """

    def record(self, event: AuditEvent) -> None:
        ...


def args_digest(arguments) -> str:
    try:
        raw = strict_json_dumps(arguments)
        encoded = raw.encode("utf-8")
    except (TypeError, ValueError, OverflowError, RecursionError, UnicodeError):
        return "unhashable"
    return hashlib.sha256(encoded).hexdigest()


class InMemoryAuditSink:
    """In-process sink intended for tests and development, not durable storage."""

    def __init__(self) -> None:
        self.events: List[AuditEvent] = []

    def record(self, event: AuditEvent) -> None:
        self.events.append(event)


class LoggingAuditSink:
    """Write strict JSON lines to a stream; write failures always propagate."""

    def __init__(self, name: str = "agent_core.audit", stream=None) -> None:
        self.name = name
        self._stream = stream if stream is not None else sys.stdout
        self._lock = threading.Lock()

    def record(self, event: AuditEvent) -> None:
        payload = {
            "audit": "agent_core",
            "logger": self.name,
            "ts": event.ts,
            "run_id": event.run_id,
            "event": event.event,
            "principal": event.principal_id,
            "role": event.role,
            "data": event.data,
        }
        line = strict_json_dumps(payload) + "\n"

        with self._lock:
            written = self._stream.write(line)
            if written != len(line):
                raise OSError("incomplete_audit_write")
            self._stream.flush()
