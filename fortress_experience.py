"""A small, persistent store of candidate experiences shared across fortresses.

Callers are responsible for sanitizing evidence before recording it. In
particular, do not pass coordinates, character names, or other sensitive game
details unless they are intentionally meant to be stored and shared.

Experiences are never promoted to lessons or treated as authoritative advice.
Retrieval returns candidates only; consumers should evaluate them in context.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
from pathlib import Path
from typing import Any, Iterator


_SCHEMA_VERSION = 1
_OUTCOMES = {"observed_success", "failed", "uncertain", "blocked"}
_ACTORS = {"ollama", "controller", "assistant", "human"}
_MAX_SNIPPET = 500


class ExperienceStore:
    """SQLite-backed cross-fortress experience store.

    Evidence sanitation is the caller's responsibility. Every operation opens
    and closes its own connection, making instances safe to reuse across calls.
    """

    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("ExperienceStore requires a disk-backed path")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as conn:
            self._initialize(conn)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    @staticmethod
    def _initialize(conn: sqlite3.Connection) -> None:
        with conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("CREATE TABLE IF NOT EXISTS store_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            row = conn.execute("SELECT value FROM store_meta WHERE key='schema_version'").fetchone()
            if row and int(row[0]) != _SCHEMA_VERSION:
                raise RuntimeError(f"Unsupported experience store schema version: {row[0]}")
            conn.execute("""CREATE TABLE IF NOT EXISTS experiences (
                incident_id TEXT PRIMARY KEY,
                fortress TEXT NOT NULL,
                problem TEXT NOT NULL,
                action TEXT NOT NULL,
                outcome TEXT NOT NULL CHECK(outcome IN ('observed_success','failed','uncertain','blocked')),
                evidence TEXT NOT NULL,
                tags TEXT NOT NULL,
                versions TEXT NOT NULL,
                actor TEXT NOT NULL CHECK(actor IN ('ollama','controller','assistant','human')),
                verified INTEGER NOT NULL CHECK(verified IN (0,1)),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS experience_recent ON experiences(created_at DESC)")
            conn.execute("INSERT OR IGNORE INTO store_meta(key,value) VALUES('schema_version',?)", (str(_SCHEMA_VERSION),))

    @staticmethod
    def _text(value: str, name: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
        return value.strip()

    def record_incident(self, *, incident_id: str, fortress: str, problem: str,
                        action: str, outcome: str, evidence: dict,
                        tags: list[str], versions: dict, actor: str = "controller",
                        verified: bool = False) -> str:
        incident_id = self._text(incident_id, "incident_id")
        fortress = self._text(fortress, "fortress")
        problem = self._text(problem, "problem")
        action = self._text(action, "action")
        if outcome not in _OUTCOMES:
            raise ValueError(f"outcome must be one of {sorted(_OUTCOMES)}")
        if actor not in _ACTORS:
            raise ValueError(f"actor must be one of {sorted(_ACTORS)}")
        if not isinstance(verified, bool):
            raise ValueError("verified must be a bool")
        if not isinstance(evidence, dict) or not isinstance(versions, dict):
            raise ValueError("evidence and versions must be dictionaries")
        if not isinstance(tags, list) or any(not isinstance(tag, str) or not tag.strip() for tag in tags):
            raise ValueError("tags must be a list of non-empty strings")
        packed = (incident_id, fortress, problem, action, outcome,
                  json.dumps(evidence, sort_keys=True, ensure_ascii=False),
                  json.dumps(sorted({tag.strip() for tag in tags}), ensure_ascii=False),
                  json.dumps(versions, sort_keys=True, ensure_ascii=False), actor, int(verified))
        with self._connection() as conn:
            with conn:
                conn.execute("""INSERT OR IGNORE INTO experiences
                    (incident_id,fortress,problem,action,outcome,evidence,tags,versions,actor,verified)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""", packed)
        return incident_id

    def retrieve(self, *, tags: list[str], versions: dict, limit: int = 4) -> list[dict]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 20:
            raise ValueError("limit must be an integer from 1 to 20")
        if not isinstance(tags, list) or any(not isinstance(tag, str) or not tag.strip() for tag in tags):
            raise ValueError("tags must be a list of non-empty strings")
        if not isinstance(versions, dict):
            raise ValueError("versions must be a dictionary")
        requested_tags = {tag.strip() for tag in tags}
        with self._connection() as conn:
            rows = conn.execute("""SELECT * FROM experiences
                WHERE actor NOT IN ('assistant','human') ORDER BY created_at DESC, rowid DESC""").fetchall()
        candidates = []
        for row in rows:
            stored_versions = json.loads(row["versions"])
            if any(k not in stored_versions or stored_versions[k] != v for k, v in versions.items()):
                continue
            overlap = requested_tags.intersection(json.loads(row["tags"]))
            if not overlap:
                continue
            evidence = json.loads(row["evidence"])
            result = {
                "incident_id": row["incident_id"], "fortress": row["fortress"],
                "problem": row["problem"][:_MAX_SNIPPET], "action": row["action"][:_MAX_SNIPPET],
                "outcome": row["outcome"], "evidence": self._bounded_evidence(evidence),
                "tags": json.loads(row["tags"]), "versions": stored_versions,
                "actor": row["actor"], "verified": bool(row["verified"]),
                "relevance": len(overlap), "matched_tags": sorted(overlap),
                "created_at": row["created_at"],
            }
            candidates.append(result)
        # Rows arrive newest first; a stable relevance sort preserves recency ties.
        candidates.sort(key=lambda item: item["relevance"], reverse=True)
        return candidates[:limit]

    @classmethod
    def _bounded_evidence(cls, evidence: dict) -> dict:
        """Bound serialized evidence to a compact snippet; caller sanitizes content."""
        raw = json.dumps(evidence, ensure_ascii=False, sort_keys=True)
        if len(raw) <= _MAX_SNIPPET:
            return evidence
        return {"snippet": raw[:_MAX_SNIPPET - 1] + "…", "truncated": True}
