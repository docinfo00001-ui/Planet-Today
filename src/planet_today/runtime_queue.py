"""SQLite-backed durable task queue with idempotency, leases and bounded retries."""
from __future__ import annotations
import json
import sqlite3
import time
import uuid
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable

class RuntimeTaskStore:
    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS runtime_tasks (
                    task_id TEXT PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    task_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    result_json TEXT,
                    status TEXT NOT NULL CHECK(status IN ('PENDING','RUNNING','RETRY','COMPLETED','FAILED')),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    max_attempts INTEGER NOT NULL,
                    available_at REAL NOT NULL,
                    lease_owner TEXT,
                    lease_until REAL,
                    last_error TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(runtime_tasks)")}
            if "result_json" not in columns:
                db.execute("ALTER TABLE runtime_tasks ADD COLUMN result_json TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_runtime_tasks_ready ON runtime_tasks(status, available_at, created_at)")
            db.commit()

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.database_path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        db.execute("PRAGMA journal_mode=WAL")
        try:
            yield db
        finally:
            db.close()

    def enqueue(self, idempotency_key: str, task_type: str, payload: dict[str, Any],
                *, now: float, max_attempts: int = 3) -> dict:
        if not idempotency_key.strip() or not task_type.strip():
            raise ValueError("idempotency_key and task_type are required")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT * FROM runtime_tasks WHERE idempotency_key=?", (idempotency_key,)).fetchone()
            if existing:
                if existing["task_type"] != task_type or existing["payload_json"] != payload_json:
                    db.rollback()
                    raise ValueError("Idempotency key already exists with a different task payload")
                db.commit()
                return {"task_id": existing["task_id"], "created": False, "status": existing["status"]}
            task_id = str(uuid.uuid4())
            db.execute("""INSERT INTO runtime_tasks
                (task_id,idempotency_key,task_type,payload_json,status,attempts,max_attempts,
                 available_at,created_at,updated_at)
                VALUES (?,?,?,?, 'PENDING',0,?,?,?,?)""",
                (task_id,idempotency_key,task_type,payload_json,max_attempts,now,now,now))
            db.commit()
            return {"task_id": task_id, "created": True, "status": "PENDING"}

    def claim_next(self, worker_id: str, *, now: float, lease_seconds: int = 300,
                   task_types: set[str] | None = None) -> dict | None:
        if not worker_id.strip() or lease_seconds < 1:
            raise ValueError("worker_id and positive lease_seconds are required")
        if task_types is not None and not all(isinstance(item, str) and item.strip() for item in task_types):
            raise ValueError("task_types must contain non-empty task names")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""UPDATE runtime_tasks
                SET status=CASE WHEN attempts >= max_attempts THEN 'FAILED' ELSE 'RETRY' END,
                    lease_owner=NULL, lease_until=NULL,
                    last_error=COALESCE(last_error,'Worker lease expired'),
                    available_at=?, updated_at=?
                WHERE status='RUNNING' AND lease_until <= ?""", (now,now,now))
            query = """SELECT * FROM runtime_tasks
                WHERE status IN ('PENDING','RETRY') AND available_at <= ?"""
            parameters: list[Any] = [now]
            if task_types is not None:
                allowed = sorted(task_types)
                if not allowed:
                    db.commit()
                    return None
                placeholders = ",".join("?" for _ in allowed)
                query += f" AND task_type IN ({placeholders})"
                parameters.extend(allowed)
            query += " ORDER BY created_at, task_id LIMIT 1"
            row = db.execute(query, parameters).fetchone()
            if row is None:
                db.commit()
                return None
            db.execute("""UPDATE runtime_tasks SET status='RUNNING', attempts=attempts+1,
                lease_owner=?, lease_until=?, updated_at=? WHERE task_id=?""",
                (worker_id,now+lease_seconds,now,row["task_id"]))
            claimed = db.execute("SELECT * FROM runtime_tasks WHERE task_id=?", (row["task_id"],)).fetchone()
            db.commit()
            result=dict(claimed)
            result["payload"] = json.loads(result.pop("payload_json"))
            return result

    def complete(self, task_id: str, worker_id: str, *, now: float, result: Any = None) -> None:
        result_json = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        self._finish(task_id,worker_id,"COMPLETED",now,None,result_json)

    def renew_lease(self, task_id: str, worker_id: str, *, now: float,
                    lease_seconds: int) -> bool:
        """Extend a live lease only while this worker still owns it."""
        if lease_seconds < 1:
            raise ValueError("lease_seconds must be positive")
        with self._db() as db:
            cursor = db.execute(
                """UPDATE runtime_tasks SET lease_until=?,updated_at=?
                   WHERE task_id=? AND status='RUNNING' AND lease_owner=?
                     AND lease_until > ?""",
                (now + lease_seconds, now, task_id, worker_id, now),
            )
            return cursor.rowcount == 1

    def fail(self, task_id: str, worker_id: str, error: str, *, now: float,
             retry_delay_seconds: int = 30) -> str:
        if retry_delay_seconds < 0:
            raise ValueError("retry_delay_seconds cannot be negative")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT attempts,max_attempts,status,lease_owner,lease_until FROM runtime_tasks WHERE task_id=?",(task_id,)).fetchone()
            if (row is None or row["status"] != "RUNNING" or row["lease_owner"] != worker_id
                    or row["lease_until"] is None or row["lease_until"] <= now):
                db.rollback()
                raise ValueError("Task is not leased by this worker")
            status="RETRY" if row["attempts"] < row["max_attempts"] else "FAILED"
            available=now+retry_delay_seconds
            db.execute("""UPDATE runtime_tasks SET status=?, available_at=?, lease_owner=NULL,
                lease_until=NULL,last_error=?,result_json=NULL,updated_at=? WHERE task_id=?""",
                (status,available,error[:2000],now,task_id))
            db.commit()
            return status

    def _finish(self, task_id, worker_id, status, now, error, result_json=None):
        with self._db() as db:
            cursor=db.execute("""UPDATE runtime_tasks SET status=?,lease_owner=NULL,lease_until=NULL,
                last_error=?,result_json=?,updated_at=? WHERE task_id=? AND status='RUNNING' AND lease_owner=? AND lease_until > ?""",
                (status,error,result_json,now,task_id,worker_id,now))
            if cursor.rowcount != 1:
                raise ValueError("Task is not leased by this worker")

    def get(self, task_id: str) -> dict | None:
        with self._db() as db:
            row=db.execute("SELECT * FROM runtime_tasks WHERE task_id=?",(task_id,)).fetchone()
            if row is None:
                return None
            result=dict(row)
            result["payload"]=json.loads(result.pop("payload_json"))
            raw_result = result.pop("result_json", None)
            result["result"] = json.loads(raw_result) if raw_result else None
            return result

    def enqueue_once(self, scope_prefix: str, idempotency_key: str, task_type: str,
                     payload: dict[str, Any], *, now: float,
                     max_attempts: int = 3) -> dict:
        """Atomically allow only one task for a logical scope, even if routing changes."""
        if not scope_prefix.strip() or not idempotency_key.strip() or not task_type.strip():
            raise ValueError("scope_prefix, idempotency_key and task_type are required")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                """SELECT task_id,status,task_type,payload_json FROM runtime_tasks
                   WHERE substr(idempotency_key,1,?)=?
                   ORDER BY created_at,task_id LIMIT 1""",
                (len(scope_prefix), scope_prefix),
            ).fetchone()
            if existing:
                db.commit()
                return {
                    "task_id": existing["task_id"],
                    "created": False,
                    "status": existing["status"],
                    "task_type": existing["task_type"],
                    "payload": json.loads(existing["payload_json"]),
                }
            task_id = str(uuid.uuid4())
            db.execute(
                """INSERT INTO runtime_tasks
                   (task_id,idempotency_key,task_type,payload_json,status,attempts,max_attempts,
                    available_at,created_at,updated_at)
                   VALUES (?,?,?,?, 'PENDING',0,?,?,?,?)""",
                (task_id,idempotency_key,task_type,payload_json,max_attempts,now,now,now),
            )
            db.commit()
            return {"task_id": task_id, "created": True, "status": "PENDING"}

    def health(self, *, now: float | None = None) -> dict:
        """Report degraded queue states instead of hiding failed/expired work."""
        now = time.time() if now is None else now
        with self._db() as db:
            counts={row["status"]:row["n"] for row in db.execute(
                "SELECT status,COUNT(*) AS n FROM runtime_tasks GROUP BY status")}
            failed_count = counts.get("FAILED", 0)
            expired_lease_count = db.execute(
                """SELECT COUNT(*) FROM runtime_tasks
                   WHERE status='RUNNING' AND lease_until <= ?""", (now,)
            ).fetchone()[0]
            oldest = db.execute(
                """SELECT MIN(created_at) FROM runtime_tasks
                   WHERE status IN ('PENDING','RETRY')"""
            ).fetchone()[0]
            oldest_pending_age = max(0.0, now - oldest) if oldest is not None else 0.0
            status = "DEGRADED" if failed_count or expired_lease_count else "HEALTHY"
            return {
                "status": status,
                "database": "reachable",
                "task_counts": counts,
                "failed_count": failed_count,
                "expired_lease_count": expired_lease_count,
                "oldest_pending_age_seconds": oldest_pending_age,
            }

class RuntimeWorker:
    """One-shot worker. Call run_once from a supervised scheduler/process."""
    def __init__(self, store: RuntimeTaskStore, worker_id: str, handlers: dict[str, Any],
                 *, lease_seconds: int = 300, retry_delay_seconds: int = 30,
                 heartbeat_interval_seconds: float | None = None,
                 heartbeat_callback: Callable[[], None] | None = None,
                 allowed_task_types: set[str] | None = None):
        if not worker_id.strip():
            raise ValueError("worker_id is required")
        self.store=store
        self.worker_id=worker_id
        self.handlers=handlers
        self.lease_seconds=lease_seconds
        self.retry_delay_seconds=retry_delay_seconds
        self.heartbeat_interval_seconds = (
            max(0.1, lease_seconds / 3)
            if heartbeat_interval_seconds is None
            else max(0.01, float(heartbeat_interval_seconds))
        )
        self.heartbeat_callback = heartbeat_callback
        self.allowed_task_types = set(allowed_task_types) if allowed_task_types is not None else None

    def run_once(self, *, now: float) -> dict:
        task=self.store.claim_next(
            self.worker_id, now=now, lease_seconds=self.lease_seconds,
            task_types=self.allowed_task_types,
        )
        if task is None:
            return {"status":"IDLE"}
        handler=self.handlers.get(task["task_type"])
        if handler is None:
            error=f"No handler registered for task type: {task['task_type']}"
            status=self.store.fail(task["task_id"],self.worker_id,error,now=now,
                                   retry_delay_seconds=self.retry_delay_seconds)
            return {"status":status,"task_id":task["task_id"],"error":error}

        stop_heartbeat = threading.Event()
        lease_lost = threading.Event()
        # Use the caller's lease-time domain (also deterministic in tests),
        # advancing it with monotonic elapsed time while the handler runs.
        started_monotonic = time.monotonic()

        def lease_now():
            return now + (time.monotonic() - started_monotonic)

        def keep_lease_alive():
            interval = self.heartbeat_interval_seconds
            while not stop_heartbeat.wait(interval):
                current_time = lease_now()
                try:
                    renewed = self.store.renew_lease(
                        task["task_id"], self.worker_id, now=current_time,
                        lease_seconds=self.lease_seconds,
                    )
                except Exception:
                    renewed = False
                if not renewed:
                    lease_lost.set()
                    return
                if self.heartbeat_callback is not None:
                    try:
                        self.heartbeat_callback()
                    except Exception:
                        # A status-file failure must not invalidate a renewed task lease.
                        pass

        heartbeat = threading.Thread(
            target=keep_lease_alive, name=f"lease-{task['task_id'][:8]}", daemon=True
        )
        heartbeat.start()
        try:
            result=handler(task["payload"])
        except Exception as exc:
            stop_heartbeat.set()
            heartbeat.join(timeout=max(1.0, self.lease_seconds))
            if lease_lost.is_set():
                return {"status":"LOST_LEASE","task_id":task["task_id"]}
            error=f"{type(exc).__name__}: {exc}"
            status=self.store.fail(task["task_id"],self.worker_id,error,now=lease_now(),
                                   retry_delay_seconds=self.retry_delay_seconds)
            return {"status":status,"task_id":task["task_id"],"error":error}
        finally:
            stop_heartbeat.set()
            heartbeat.join(timeout=max(1.0, self.lease_seconds))

        if lease_lost.is_set():
            return {"status":"LOST_LEASE","task_id":task["task_id"]}
        self.store.complete(task["task_id"],self.worker_id,now=lease_now(),result=result)
        return {"status":"COMPLETED","task_id":task["task_id"],"result":result}