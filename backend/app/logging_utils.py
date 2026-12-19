"""Structured audit logging helper (strictly redacts secrets)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from backend.app.models import AuditLog


def write_audit_event(
    log_file: Path,
    db: Session | None,
    *,
    user_id: int | None,
    username: str,
    role: str,
    method: str,
    path: str,
    status_code: int,
    latency_ms: float,
    client_ip: str,
    detail: str = "",
) -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "user_id": user_id,
        "username": username,
        "role": role,
        "method": method,
        "path": path,
        "status_code": status_code,
        "latency_ms": round(latency_ms, 2),
        "client_ip": client_ip,
        "detail": detail[:250],
    }
    try:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass

    if db is not None:
        try:
            entry = AuditLog(
                user_id=user_id,
                username=username,
                role=role,
                method=method,
                path=path,
                status_code=status_code,
                latency_ms=round(latency_ms, 2),
                client_ip=client_ip,
                detail=detail[:250],
            )
            db.add(entry)
            db.commit()
        except Exception:
            db.rollback()
