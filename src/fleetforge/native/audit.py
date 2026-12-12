"""Static audit of the native sources (T-NAT-18, docs/15 section 7).

The native core must hold integers only, with no hidden randomness, no wall clock and no
unordered containers. The audit reads the sources as text: it never compiles them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

NATIVE_ROOT = Path(__file__).resolve().parents[3] / "native"
AUDITED_FOLDERS = ("src", "include", "bindings")
SOURCE_SUFFIXES = (".cpp", ".hpp", ".h", ".c")


@dataclass(frozen=True)
class Rule:
    """One forbidden construct and the reason it is forbidden."""

    pattern: str
    reason: str


RULES: tuple[Rule, ...] = (
    Rule(r"\bfloat\b", "floating-point type"),
    Rule(r"\bdouble\b", "floating-point type"),
    Rule(r"\blong double\b", "floating-point type"),
    Rule(r"<random>", "randomness header"),
    Rule(r"\bstd::rand\b", "C randomness"),
    Rule(r"\bstd::random_device\b", "randomness"),
    Rule(r"\bstd::mt19937\b", "randomness engine"),
    Rule(r"std::unordered_map", "unordered container"),
    Rule(r"std::unordered_set", "unordered container"),
    Rule(r"\bstd::map\b", "ordered associative container, use fixed arrays"),
    Rule(r"\bstd::set\b", "ordered associative container, use fixed arrays"),
    Rule(r"std::chrono", "wall clock"),
    Rule(r"\btime\s*\(", "wall clock"),
    Rule(r"\bstd::thread\b", "threads inside the engine"),
    Rule(r"#\s*include\s*<ctime>", "wall clock header"),
)


def findings_in_text(text: str) -> list[str]:
    """Every rule violation in one source text, as ``line: reason`` strings."""
    found: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for rule in RULES:
            if re.search(rule.pattern, line):
                found.append(f"{number}: {rule.reason} ({rule.pattern})")
    return found


def audited_files(root: Path = NATIVE_ROOT) -> list[Path]:
    """Every native source file the rules apply to."""
    files: list[Path] = []
    for folder in AUDITED_FOLDERS:
        directory = root / folder
        if not directory.is_dir():
            continue
        files.extend(
            sorted(
                path
                for path in directory.rglob("*")
                if path.suffix in SOURCE_SUFFIXES and path.is_file()
            )
        )
    return files


def audit(paths: Iterable[Path]) -> list[str]:
    """Rule violations across the given files, as ``path:line: reason`` strings."""
    problems: list[str] = []
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        problems.extend(f"{path.name}: {item}" for item in findings_in_text(text))
    return problems


__all__ = [
    "AUDITED_FOLDERS",
    "NATIVE_ROOT",
    "RULES",
    "audit",
    "audited_files",
    "findings_in_text",
]
