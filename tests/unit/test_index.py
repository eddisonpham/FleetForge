"""T-IDX-1..6: the SQLite index over the runs folder (B-013)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from fleetforge.recording.index import (
    INDEX_NAME,
    index_file,
    query,
    record_episode,
    sync,
)


def _episode(
    root: Path,
    episode_id: str,
    *,
    scenario: str = "nominal",
    delivered: int = 5,
    shipped: int = 4,
    profit: int = 100,
    ticks: int = 10,
    ok: bool = True,
) -> Path:
    folder = root / episode_id
    folder.mkdir()
    (folder / "manifest.json").write_text(
        json.dumps(
            {
                "episode_id": episode_id,
                "scenario_name": scenario,
                "seeds": {"world": 7},
                "ticks": ticks,
                "human_involved": False,
            }
        ),
        "utf-8",
    )
    (folder / "summary.json").write_text(
        json.dumps(
            {
                "counters": {
                    "admitted": 9,
                    "combined": 4,
                    "delivered": delivered,
                    "shipped": shipped,
                },
                "economics": {"revenue": profit + 50, "cost_total": 50, "profit": profit},
                "events_total": 2,
            }
        ),
        "utf-8",
    )
    (folder / "validation.json").write_text(json.dumps({"ok": ok}), "utf-8")
    return folder


def test_index_lists_episodes_newest_first(tmp_path: Path) -> None:
    """T-IDX-1: every episode folder becomes one row, newest name first."""
    _episode(tmp_path, "nominal-aaa")
    _episode(tmp_path, "nominal-bbb", delivered=7, profit=250, ok=False)
    (tmp_path / ".tmp-junk").mkdir()
    (tmp_path / "notes.txt").write_text("not an episode", "utf-8")

    rows = query(tmp_path)
    assert [row["episode_id"] for row in rows] == ["nominal-bbb", "nominal-aaa"]
    assert rows[0]["delivered"] == 7
    assert rows[0]["profit"] == 250
    assert rows[0]["revenue"] == 300
    assert rows[0]["cost_total"] == 50
    assert rows[0]["shipped"] == 4
    assert rows[0]["events"] == 2
    assert rows[0]["validation_ok"] is False
    assert rows[0]["seeds"] == {"world": 7}
    assert index_file(tmp_path).is_file()


def test_index_sorts_and_filters(tmp_path: Path) -> None:
    """T-IDX-2: history and comparisons sort by profit or shipments, and filter by scenario."""
    _episode(tmp_path, "nominal-aaa", profit=100, shipped=2)
    _episode(tmp_path, "single_claw-bbb", scenario="single_claw", profit=900, shipped=9)
    _episode(tmp_path, "nominal-ccc", profit=500, shipped=5)

    assert [row["episode_id"] for row in query(tmp_path, sort="profit")] == [
        "single_claw-bbb",
        "nominal-ccc",
        "nominal-aaa",
    ]
    assert [row["episode_id"] for row in query(tmp_path, sort="shipped")][0] == "single_claw-bbb"
    assert [row["episode_id"] for row in query(tmp_path, scenario="nominal")] == [
        "nominal-ccc",
        "nominal-aaa",
    ]
    assert [row["episode_id"] for row in query(tmp_path, scenario="nominal", limit=1)] == [
        "nominal-ccc"
    ]


def test_index_rebuilds_only_changed_folders(tmp_path: Path) -> None:
    """T-IDX-3: an unchanged manifest is never re-read; a rewritten one is."""
    folder = _episode(tmp_path, "nominal-aaa", profit=100)
    query(tmp_path)
    summary = folder / "summary.json"
    payload = json.loads(summary.read_text("utf-8"))
    payload["economics"]["profit"] = 777
    summary.write_text(json.dumps(payload), "utf-8")
    (folder / "manifest.json").touch()
    assert query(tmp_path)[0]["profit"] == 777


def test_index_drops_deleted_episodes(tmp_path: Path) -> None:
    """T-IDX-4: a removed folder leaves no row behind."""
    folder = _episode(tmp_path, "nominal-aaa")
    assert len(query(tmp_path)) == 1
    for child in folder.iterdir():
        child.unlink()
    folder.rmdir()
    assert query(tmp_path) == []


def test_record_episode_adds_one_row(tmp_path: Path) -> None:
    """T-IDX-5: a save indexes its own episode without a full scan."""
    folder = _episode(tmp_path, "nominal-aaa", profit=42)
    record_episode(folder)
    rows = query(tmp_path)
    assert len(rows) == 1
    assert rows[0]["profit"] == 42


def test_index_falls_back_to_a_scan_when_sqlite_fails(tmp_path: Path) -> None:
    """T-IDX-6: a broken index file still answers from the folders."""
    _episode(tmp_path, "nominal-aaa", profit=11)
    index_file(tmp_path).write_bytes(b"not a database")
    rows = query(tmp_path)
    assert [row["episode_id"] for row in rows] == ["nominal-aaa"]
    assert rows[0]["profit"] == 11


def test_sync_reports_the_episode_count(tmp_path: Path) -> None:
    """T-IDX-1: sync returns how many episodes the index holds."""
    _episode(tmp_path, "nominal-aaa")
    _episode(tmp_path, "nominal-bbb")
    assert sync(tmp_path) == 2
    with sqlite3.connect(index_file(tmp_path)) as connection:
        count = connection.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
    assert count == 2
    assert INDEX_NAME == ".index.sqlite"
