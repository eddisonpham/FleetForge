"""Master agent: plan, dispatch, verify coverage, and report the swarm run.

    uv run python work/swarm/master.py [--timeout 1500] [--only a,b]

The master never tests the product itself. It owns the plan, starts one worker
process per domain in parallel, checks that every planned case came back with
evidence, and writes ``work/swarm/report.md`` plus ``results.json``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from common import FAIL, PASS, ROOT, SKIP, SWARM
from plan import AGENTS, STAGES, planned_cases

ARTIFACTS = SWARM / ".artifacts"


def preflight() -> list[str]:
    notes: list[str] = []
    exe = shutil.which("fleetforge")
    notes.append(f"console script: {exe or 'uv module fallback'}")
    viewer = ROOT / "src" / "fleetforge" / "server" / "static" / "index.html"
    notes.append(f"viewer build: {'present' if viewer.is_file() else 'MISSING'}")
    try:
        import playwright  # noqa: F401

        notes.append("playwright: installed")
    except Exception:  # noqa: BLE001
        notes.append("playwright: MISSING (browser agents will skip)")
    import platform

    notes.append(f"python: {platform.python_version()} on {platform.system()}")
    return notes


def dispatch(agent: str, timeout: float) -> tuple[int, Path, Path]:
    out = ARTIFACTS / f"{agent}.json"
    log = ARTIFACTS / f"{agent}.log"
    script = SWARM / "agents" / f"{agent}.py"
    handle = log.open("w", encoding="utf-8")
    started = time.perf_counter()
    proc = subprocess.Popen(
        [sys.executable, str(script), "--out", str(out)],
        cwd=str(ROOT),
        stdout=handle,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
        code = -9
    finally:
        handle.close()
    elapsed = time.perf_counter() - started
    print(f"  {agent:<20} exit {code:>3} in {elapsed:6.1f}s", flush=True)
    return code, out, log


def load(path: Path, agent: str) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if payload.get("agent") != agent:
        return None
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="FleetForge black-box swarm master")
    parser.add_argument("--timeout", type=float, default=1500.0, help="per agent seconds")
    parser.add_argument("--only", default="", help="comma separated agent slugs")
    parser.add_argument("--no-report", action="store_true")
    args = parser.parse_args()

    wanted = [slug.strip() for slug in args.only.split(",") if slug.strip()]
    plan = [agent for agent in AGENTS if not wanted or agent.slug in wanted]
    if not plan:
        print(f"no such agent; plan has {[agent.slug for agent in AGENTS]}")
        return 2

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    for stale in ARTIFACTS.glob("*.json"):
        stale.unlink()

    print("MASTER PLAN")
    for agent in plan:
        print(f"  {agent.slug:<20} {agent.cases:>2} cases  {agent.domain}")
        print(f"  {'':<20} {agent.role}")
    print(f"  total {planned_cases() if not wanted else sum(a.cases for a in plan)} cases")
    for note in preflight():
        print(f"  - {note}")

    started = time.time()
    print("\nDISPATCH (parallel)")
    results = {agent.slug: dispatch(agent.slug, args.timeout) for agent in plan}

    rows: list[dict[str, Any]] = []
    problems: list[str] = []
    for agent in plan:
        code, out, log = results[agent.slug]
        payload = load(out, agent.slug)
        if payload is None:
            problems.append(f"{agent.slug}: no machine-readable result (exit {code}, log {log.name})")
            continue
        cases = payload.get("cases", [])
        rows.extend([{**row, "agent": agent.slug, "domain": agent.domain} for row in cases])
        if len(cases) != agent.cases:
            problems.append(
                f"{agent.slug}: planned {agent.cases} cases, got {len(cases)}"
            )
        for row in cases:
            if row.get("status") not in (PASS, FAIL, SKIP):
                problems.append(f"{agent.slug}/{row.get('id')}: bad status {row.get('status')!r}")
            if not row.get("title"):
                problems.append(f"{agent.slug}/{row.get('id')}: no title")
            if not row.get("id"):
                problems.append(f"{agent.slug}: a case has no id")

    seen: set[str] = set()
    for row in rows:
        if row["id"] in seen:
            problems.append(f"duplicate case id {row['id']}")
        seen.add(row["id"])

    totals = {status: sum(1 for row in rows if row["status"] == status) for status in (PASS, FAIL, SKIP)}
    stages = {stage: [row for row in rows if row["stage"] == stage] for stage in STAGES}
    empty_stages = [stage for stage, stage_rows in stages.items() if not stage_rows]

    elapsed = time.time() - started
    failures = [row for row in rows if row["status"] == FAIL]
    skips = [row for row in rows if row["status"] == SKIP]

    print("\nSWARM RESULT")
    print(f"  {totals[PASS]} passed, {totals[FAIL]} failed, {totals[SKIP]} skipped "
          f"of {len(rows)} in {elapsed:.1f}s")
    if skips:
        for row in skips:
            print(f"  SKIP {row['agent']}/{row['id']}: {row['detail'][:160]}")
    if failures:
        print("  FAILURES")
        for row in failures:
            print(f"  - {row['agent']}/{row['id']} [{row['stage']}] {row['detail'][:220]}")
    if problems:
        print("  COVERAGE PROBLEMS")
        for problem in problems:
            print(f"  - {problem}")
    if empty_stages:
        print(f"  stages without a case: {', '.join(empty_stages)}")

    if not args.no_report:
        write_report(plan, rows, totals, stages, failures, skips, problems, elapsed, args.timeout)

    clean = not failures and not problems and not empty_stages
    return 0 if clean else 1


def write_report(
    plan: list[Any],
    rows: list[dict[str, Any]],
    totals: dict[str, int],
    stages: dict[str, list[dict[str, Any]]],
    failures: list[dict[str, Any]],
    skips: list[dict[str, Any]],
    problems: list[str],
    elapsed: float,
    timeout: float,
) -> None:
    lines: list[str] = []
    lines.append("# FleetForge black-box swarm report")
    lines.append("")
    lines.append(f"Run: {time.strftime('%Y-%m-%d %H:%M:%S')} · {elapsed:.1f}s wall time")
    lines.append("")
    lines.append(
        f"**{totals[PASS]} passed, {totals[FAIL]} failed, {totals[SKIP]} skipped "
        f"of {len(rows)} cases** across {len(plan)} parallel agents."
    )
    lines.append("")
    lines.append("Method: every agent drives the product from outside — the installed")
    lines.append("`fleetforge` command, the real HTTP and WebSocket server, the built")
    lines.append("viewer in Chromium, and the documented Python API. No simulator module")
    lines.append("is imported by an agent, and every agent boots its own isolated server.")
    lines.append("")
    lines.append("## Plan and result per agent")
    lines.append("")
    lines.append("| Agent | Domain | Planned | Passed | Failed | Skipped |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: |")
    for agent in plan:
        agent_rows = [row for row in rows if row["agent"] == agent.slug]
        lines.append(
            f"| {agent.slug} | {agent.domain} | {agent.cases} | "
            f"{sum(1 for r in agent_rows if r['status'] == PASS)} | "
            f"{sum(1 for r in agent_rows if r['status'] == FAIL)} | "
            f"{sum(1 for r in agent_rows if r['status'] == SKIP)} |"
        )
    lines.append("")
    lines.append("## Pipeline stage coverage")
    lines.append("")
    lines.append("| Stage | Cases | Passed | Failed | Skipped |")
    lines.append("| --- | ---: | ---: | ---: | ---: |")
    for stage, stage_rows in stages.items():
        lines.append(
            f"| {stage} | {len(stage_rows)} | "
            f"{sum(1 for r in stage_rows if r['status'] == PASS)} | "
            f"{sum(1 for r in stage_rows if r['status'] == FAIL)} | "
            f"{sum(1 for r in stage_rows if r['status'] == SKIP)} |"
        )
    lines.append("")
    if failures:
        lines.append("## Failures")
        lines.append("")
        for row in failures:
            lines.append(f"- **{row['agent']}/{row['id']}** [{row['stage']}] — {row['detail']}")
        lines.append("")
    if skips:
        lines.append("## Skips")
        lines.append("")
        for row in skips:
            lines.append(f"- {row['agent']}/{row['id']} — {row['detail']}")
        lines.append("")
    if problems:
        lines.append("## Coverage problems")
        lines.append("")
        for problem in problems:
            lines.append(f"- {problem}")
        lines.append("")
    lines.append("## Every case")
    lines.append("")
    lines.append("| Agent | Case | Stage | Status | ms | Evidence |")
    lines.append("| --- | --- | --- | --- | ---: | --- |")
    for row in rows:
        detail = row["detail"].replace("|", "/")[:180]
        lines.append(
            f"| {row['agent']} | {row['id']} | {row['stage']} | {row['status']} | "
            f"{row['ms']} | {detail or row['title']} |"
        )
    lines.append("")
    (SWARM / "report.md").write_text("\n".join(lines), encoding="utf-8")
    (SWARM / "results.json").write_text(
        json.dumps(
            {
                "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "elapsed_s": round(elapsed, 1),
                "timeout_per_agent_s": timeout,
                "totals": totals,
                "problems": problems,
                "cases": rows,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n  wrote {SWARM / 'report.md'}")
    print(f"  wrote {SWARM / 'results.json'}")


if __name__ == "__main__":
    sys.exit(main())
