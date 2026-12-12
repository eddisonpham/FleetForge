"""A SQLite index over the runs folder (B-013).

An episode stays an immutable folder; the index is a derived cache beside it. Every row is
rebuilt from ``manifest.json``, ``summary.json`` and ``validation.json``, so the folder is still
the only source of truth: delete the index and the next call rebuilds it. A folder whose
manifest is unchanged is never re-read.

If SQLite cannot be used (a read-only volume, a locked file), the same rows come from a plain
directory scan, so the episode list always answers.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

INDEX_NAME = ".index.sqlite"

_CREATE = """
CREATE TABLE IF NOT EXISTS episodes (
    episode_id TEXT PRIMARY KEY,
    scenario TEXT,
    seeds TEXT,
    ticks INTEGER,
    admitted INTEGER,
    combined INTEGER,
    delivered INTEGER,
    shipped INTEGER,
    revenue INTEGER,
    cost_total INTEGER,
    profit INTEGER,
    events INTEGER,
    validation_ok INTEGER,
    human_involved INTEGER,
    mtime_ns INTEGER
)
"""

_ORDER = {
    "recent": "episode_id DESC",
    "profit": "profit DESC, episode_id DESC",
    "shipped": "shipped DESC, episode_id DESC",
    "delivered": "delivered DESC, episode_id DESC",
}
SORTS = tuple(_ORDER)


def index_file(runs_dir: Path | str) -> Path:
    """Path of the index that belongs to a runs folder."""
    return Path(runs_dir) / INDEX_NAME


def _json(path: Path) -> dict[str, Any]:
    try:
        return dict(json.loads(path.read_text("utf-8")))
    except (OSError, ValueError):
        return {}


def episode_row(folder: Path) -> dict[str, Any] | None:
    """One index row from an episode folder, or None when it holds no manifest."""
    manifest_file = folder / "manifest.json"
    if not manifest_file.is_file():
        return None
    manifest = _json(manifest_file)
    summary = _json(folder / "summary.json")
    validation = _json(folder / "validation.json")
    economics = summary.get("economics") or {}
    counters = summary.get("counters") or {}
    return {
        "episode_id": str(manifest.get("episode_id", folder.name)),
        "scenario": manifest.get("scenario_name"),
        "seeds": json.dumps(manifest.get("seeds", {}), sort_keys=True),
        "ticks": int(manifest.get("ticks") or 0),
        "admitted": int(counters.get("admitted") or 0),
        "combined": int(counters.get("combined") or 0),
        "delivered": int(counters.get("delivered") or 0),
        "shipped": int(counters.get("shipped") or 0),
        "revenue": int(economics.get("revenue") or 0),
        "cost_total": int(economics.get("cost_total") or 0),
        "profit": int(economics.get("profit") or 0),
        "events": int(summary.get("events_total") or 0),
        "validation_ok": 1 if validation.get("ok") else 0,
        "human_involved": 1 if manifest.get("human_involved") else 0,
        "mtime_ns": manifest_file.stat().st_mtime_ns,
    }


def _episode_folders(runs_dir: Path) -> list[Path]:
    if not runs_dir.is_dir():
        return []
    return sorted(
        (
            path
            for path in runs_dir.iterdir()
            if path.is_dir()
            and not path.name.startswith(".")
            and (path / "manifest.json").is_file()
        ),
        reverse=True,
    )


def _connect(runs_dir: Path) -> sqlite3.Connection:
    runs_dir.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(index_file(runs_dir), timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute(_CREATE)
    return connection


def sync(runs_dir: Path | str) -> int:
    """Bring the index up to date with the folder; returns how many episodes it holds."""
    root = Path(runs_dir)
    folders = _episode_folders(root)
    with closing(_connect(root)) as connection:
        known = {
            row["episode_id"]: int(row["mtime_ns"])
            for row in connection.execute("SELECT episode_id, mtime_ns FROM episodes")
        }
        fresh: list[dict[str, Any]] = []
        seen: set[str] = set()
        for folder in folders:
            row = episode_row(folder)
            if row is None:
                continue
            seen.add(row["episode_id"])
            if known.get(row["episode_id"]) != row["mtime_ns"]:
                fresh.append(row)
        stale = [episode_id for episode_id in known if episode_id not in seen]
        with connection:
            for row in fresh:
                columns = ", ".join(row)
                marks = ", ".join("?" for _ in row)
                connection.execute(
                    f"INSERT OR REPLACE INTO episodes ({columns}) VALUES ({marks})",
                    tuple(row.values()),
                )
            for episode_id in stale:
                connection.execute("DELETE FROM episodes WHERE episode_id = ?", (episode_id,))
    return len(seen)


def record_episode(folder: Path | str) -> None:
    """Add or refresh one episode after a save; a read-only folder is not an error."""
    path = Path(folder)
    row = episode_row(path)
    if row is None:
        return
    try:
        with closing(_connect(path.parent)) as connection, connection:
            columns = ", ".join(row)
            marks = ", ".join("?" for _ in row)
            connection.execute(
                f"INSERT OR REPLACE INTO episodes ({columns}) VALUES ({marks})",
                tuple(row.values()),
            )
    except sqlite3.Error:
        return


def _payload(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    payload["seeds"] = json.loads(payload.get("seeds") or "{}")
    payload["validation_ok"] = bool(payload["validation_ok"])
    payload["human_involved"] = bool(payload["human_involved"])
    payload.pop("mtime_ns", None)
    return payload


def _select(root: Path, scenario: str | None, sort: str, limit: int | None) -> list[dict[str, Any]]:
    where = "" if scenario is None else " WHERE scenario = ?"
    params: list[Any] = [] if scenario is None else [scenario]
    statement = f"SELECT * FROM episodes{where} ORDER BY {_ORDER[sort]}"
    if limit is not None:
        statement += " LIMIT ?"
        params.append(int(limit))
    with closing(_connect(root)) as connection:
        return [_payload(row) for row in connection.execute(statement, params)]


def _scan(root: Path, scenario: str | None, sort: str, limit: int | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for folder in _episode_folders(root):
        row = episode_row(folder)
        if row is None or (scenario is not None and row["scenario"] != scenario):
            continue
        rows.append(row)
    key = "episode_id" if sort == "recent" else sort
    rows.sort(key=lambda item: (item[key], item["episode_id"]), reverse=True)
    return [_payload(row) for row in (rows if limit is None else rows[: int(limit)])]


def query(
    runs_dir: Path | str,
    scenario: str | None = None,
    sort: str = "recent",
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Episode rows in the requested order, rebuilding the index first."""
    if sort not in _ORDER:
        raise ValueError(f"unknown sort {sort!r}; use one of {SORTS}")
    if limit is not None:
        limit = max(1, min(int(limit), 500))
    root = Path(runs_dir)
    try:
        sync(root)
        return _select(root, scenario, sort, limit)
    except sqlite3.Error:
        return _scan(root, scenario, sort, limit)


__all__ = ["INDEX_NAME", "SORTS", "episode_row", "index_file", "query", "record_episode", "sync"]
