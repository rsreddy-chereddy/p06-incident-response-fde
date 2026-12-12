"""Append-only JSONL audit log with a hash chain, so tampering with past entries is detectable."""
from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any


class AuditLogger:
    def __init__(self, path: str = "audit.log.jsonl"):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._last_hash = self._read_last_hash()

    def _read_last_hash(self) -> str:
        if not self.path.exists():
            return "GENESIS"
        last = "GENESIS"
        with self.path.open() as f:
            for line in f:
                if line.strip():
                    last = json.loads(line)["hash"]
        return last

    def log(self, actor: str, action: str, resource: str = "", decision: str = "",
            details: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            entry = {
                "id": str(uuid.uuid4()), "ts": time.time(), "actor": actor, "action": action,
                "resource": resource, "decision": decision, "details": details or {},
                "prev_hash": self._last_hash,
            }
            payload = json.dumps(entry, sort_keys=True, default=str)
            entry["hash"] = hashlib.sha256(payload.encode()).hexdigest()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a") as f:
                f.write(json.dumps(entry, default=str) + "\n")
            self._last_hash = entry["hash"]
            return entry

    def verify(self) -> bool:
        prev = "GENESIS"
        if not self.path.exists():
            return True
        with self.path.open() as f:
            for line in f:
                e = json.loads(line)
                h = e.pop("hash")
                if e["prev_hash"] != prev:
                    return False
                if hashlib.sha256(json.dumps(e, sort_keys=True, default=str).encode()).hexdigest() != h:
                    return False
                prev = h
        return True
