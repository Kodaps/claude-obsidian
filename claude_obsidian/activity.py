"""Opt-in agent activity records and deterministic daily summaries.

The Claude ``Stop`` hook may append one bounded JSON line per finished turn to
``.vault-meta/activity/YYYY-MM-DD.jsonl``. That file is runtime state, like a
queue: it is never knowledge, never under ``wiki/``, and never read into model
context by a hook. A reviewed journal transaction folds the summary into the
daily page.

Recording requires ``CLAUDE_OBSIDIAN_ACTIVITY_LOG=1``. A record holds only a
timestamp, a hashed session identifier, the project folder name, and the git
branch. It never holds prompts, responses, tool calls, or paths.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Mapping

from .hook_adapter import _bounded_regular_bytes, _safe_directory, _workspace_config_parent
from .paths import VaultSelectionError, canonical, is_relative_to, resolve_vault_root


ACTIVITY_SCHEMA = "claude-obsidian.activity.v1"
SUMMARY_SCHEMA = "claude-obsidian.activity-summary.v1"
ENV_FLAG = "CLAUDE_OBSIDIAN_ACTIVITY_LOG"
ACTIVITY_DIR = ".vault-meta/activity"
MAX_HOOK_INPUT_BYTES = 64 * 1024
MAX_DAY_BYTES = 1024 * 1024
MAX_RECORD_BYTES = 512
MAX_HEAD_BYTES = 4 * 1024
MAX_NAME_CHARS = 80
SESSION_GAP = timedelta(minutes=30)
TURN_CREDIT = timedelta(minutes=1)
_UNSAFE_NAME = re.compile(r"[^\w ./@+-]")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def recording_enabled(environ: Mapping[str, str] | None = None) -> bool:
    env = os.environ if environ is None else environ
    return env.get(ENV_FLAG) == "1"


def _clean_name(value: str) -> str:
    cleaned = _UNSAFE_NAME.sub("_", value).strip()
    return cleaned[:MAX_NAME_CHARS] or "unknown"


def _read_small(path: Path) -> str | None:
    try:
        metadata = path.lstat()
    except OSError:
        return None
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_HEAD_BYTES:
        return None
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def git_branch(project: Path) -> str | None:
    """Read the checked-out branch from ``.git/HEAD`` without running git."""

    marker = project / ".git"
    head: Path | None = None
    if marker.is_dir() and not marker.is_symlink():
        head = marker / "HEAD"
    else:
        pointer = _read_small(marker)
        if pointer and pointer.startswith("gitdir:"):
            gitdir = Path(pointer[len("gitdir:"):].strip())
            if not gitdir.is_absolute():
                gitdir = project / gitdir
            head = gitdir / "HEAD"
    if head is None:
        return None
    text = _read_small(head)
    if not text:
        return None
    text = text.strip()
    prefix = "ref: refs/heads/"
    if text.startswith(prefix):
        return _clean_name(text[len(prefix):])
    return "detached"


def _vault_for_recording(project: Path, environ: Mapping[str, str], plugin_root: Path | str | None) -> Path | None:
    try:
        selection = resolve_vault_root(
            start=project,
            environ=environ,
            plugin_root=plugin_root,
            allow_plugin_root=False,
        )
    except VaultSelectionError:
        return None
    root = selection.root
    # A project's own workspace config must not route records into a vault
    # outside that workspace; the global environment variable may.
    if selection.source == "workspace-config":
        workspace = _workspace_config_parent(project)
        if workspace is None or not (root == workspace or is_relative_to(root, workspace)):
            return None
    return root


def build_record(payload: Mapping[str, Any], *, now: datetime | None = None) -> tuple[str, dict[str, Any]] | None:
    """Return the local day and the record for one finished turn."""

    cwd = payload.get("cwd")
    session = payload.get("session_id")
    if not isinstance(cwd, str) or not cwd or not isinstance(session, str) or not session:
        return None
    project = canonical(cwd)
    moment = (now or datetime.now().astimezone()).replace(microsecond=0)
    record: dict[str, Any] = {
        "schema": ACTIVITY_SCHEMA,
        "ts": moment.isoformat(),
        "session": hashlib.sha256(session.encode("utf-8")).hexdigest()[:16],
        "project": _clean_name(project.name),
    }
    branch = git_branch(project)
    if branch:
        record["branch"] = branch
    return moment.date().isoformat(), record


def _ensure_activity_directory(root: Path) -> Path | None:
    meta = root / ".vault-meta"
    if not meta.exists():
        return None
    if not _safe_directory(root, meta):
        return None
    directory = root / ACTIVITY_DIR
    if not directory.exists():
        try:
            directory.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError:
            return None
    if not _safe_directory(root, directory):
        return None
    return directory


def append_record(root: Path, day: str, record: Mapping[str, Any]) -> bool:
    directory = _ensure_activity_directory(root)
    if directory is None or not _DAY.fullmatch(day):
        return False
    line = (json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    if len(line) > MAX_RECORD_BYTES:
        return False
    flags = (
        os.O_WRONLY
        | os.O_APPEND
        | os.O_CREAT
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NONBLOCK", 0)
        | getattr(os, "O_BINARY", 0)
    )
    try:
        descriptor = os.open(directory / f"{day}.jsonl", flags, 0o600)
    except OSError:
        return False
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size + len(line) > MAX_DAY_BYTES:
            return False
        # One write below PIPE_BUF keeps concurrent sessions' lines whole.
        return os.write(descriptor, line) == len(line)
    except OSError:
        return False
    finally:
        os.close(descriptor)


def record_stop(
    raw_input: bytes,
    *,
    environ: Mapping[str, str] | None = None,
    plugin_root: Path | str | None = None,
    now: datetime | None = None,
) -> bool:
    """Record one finished turn from Stop hook input. Silent on every failure."""

    env = os.environ if environ is None else environ
    if not recording_enabled(env) or len(raw_input) > MAX_HOOK_INPUT_BYTES:
        return False
    try:
        payload = json.loads(raw_input.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        return False
    if not isinstance(payload, dict):
        return False
    built = build_record(payload, now=now)
    if built is None:
        return False
    day, record = built
    root = _vault_for_recording(canonical(payload["cwd"]), env, plugin_root)
    if root is None:
        return False
    return append_record(root, day, record)


def record_hook_stdin(
    *,
    stream: Any = None,
    environ: Mapping[str, str] | None = None,
    plugin_root: Path | str | None = None,
) -> bool:
    """Read bounded Stop hook input from stdin and record it. Never raises."""

    import sys

    env = os.environ if environ is None else environ
    if not recording_enabled(env):
        return False
    source = sys.stdin if stream is None else stream
    try:
        if source is None or source.isatty():
            return False
        buffer = getattr(source, "buffer", source)
        raw = buffer.read(MAX_HOOK_INPUT_BYTES + 1)
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        return record_stop(raw, environ=env, plugin_root=plugin_root)
    except (OSError, ValueError):
        return False


def read_records(root: Path, day: str) -> list[dict[str, Any]]:
    if not _DAY.fullmatch(day):
        raise ValueError(f"date must be YYYY-MM-DD: {day}")
    root = canonical(root)
    path = root / ACTIVITY_DIR / f"{day}.jsonl"
    if not path.exists():
        return []
    data = _bounded_regular_bytes(root, path, MAX_DAY_BYTES)
    if data is None:
        return []
    records: list[dict[str, Any]] = []
    for line in data[:MAX_DAY_BYTES].decode("utf-8", errors="replace").splitlines():
        try:
            item = json.loads(line)
            moment = datetime.fromisoformat(item["ts"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            continue
        if not isinstance(item, dict) or item.get("schema") != ACTIVITY_SCHEMA:
            continue
        if not isinstance(item.get("session"), str) or not isinstance(item.get("project"), str):
            continue
        item["_moment"] = moment
        records.append(item)
    return records


def _spans(moments: Iterable[datetime]) -> list[tuple[datetime, datetime]]:
    spans: list[tuple[datetime, datetime]] = []
    for moment in sorted(moments):
        if spans and moment - spans[-1][1] <= SESSION_GAP:
            spans[-1] = (spans[-1][0], moment)
        else:
            spans.append((moment, moment))
    # Stop marks the end of a turn; credit each span one minute for the turn
    # that opened it.
    return [(start - TURN_CREDIT, end) for start, end in spans]


def _minutes(spans: Iterable[tuple[datetime, datetime]]) -> int:
    return round(sum((end - start).total_seconds() for start, end in spans) / 60)


def _union(spans: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    merged: list[tuple[datetime, datetime]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def summarize(root: Path, day: str) -> dict[str, Any]:
    records = read_records(root, day)
    sessions: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        sessions.setdefault(record["session"], []).append(record)

    projects: dict[str, dict[str, Any]] = {}
    every_span: list[tuple[datetime, datetime]] = []
    for items in sessions.values():
        spans = _spans(item["_moment"] for item in items)
        every_span.extend(spans)
        name = items[-1]["project"]
        entry = projects.setdefault(
            name,
            {"project": name, "branches": set(), "sessions": 0, "turns": 0, "spans": []},
        )
        entry["sessions"] += 1
        entry["turns"] += len(items)
        entry["spans"].extend(spans)
        entry["branches"].update(item["branch"] for item in items if isinstance(item.get("branch"), str))

    rows = []
    for entry in projects.values():
        spans = entry.pop("spans")
        rows.append(
            {
                **entry,
                "branches": sorted(entry["branches"]),
                "minutes": _minutes(spans),
                "first": min(start for start, _ in spans).strftime("%H:%M"),
                "last": max(end for _, end in spans).strftime("%H:%M"),
            }
        )
    rows.sort(key=lambda row: (-row["minutes"], row["project"]))
    return {
        "schema": SUMMARY_SCHEMA,
        "date": day,
        "agent_sessions": len(sessions),
        "agent_turns": len(records),
        "agent_minutes": sum(row["minutes"] for row in rows),
        "agent_wall_minutes": _minutes(_union(every_span)),
        "agent_projects": sorted(projects),
        "projects": rows,
    }


def _count(value: int, noun: str) -> str:
    return f"{value} {noun}" + ("" if value == 1 else "s")


def render_markdown(summary: Mapping[str, Any]) -> str:
    lines = ["## Agent activity", ""]
    if not summary["projects"]:
        lines.append("No agent turns were recorded.")
        return "\n".join(lines) + "\n"
    lines += [
        "> Generated from Claude Code turn records. Minutes are estimates: a gap of",
        "> more than 30 minutes ends a span, and parallel sessions each count.",
        "",
        f"{_count(summary['agent_sessions'], 'session')}, "
        f"{_count(summary['agent_turns'], 'turn')}, "
        f"{_count(summary['agent_minutes'], 'agent minute')} across "
        f"{_count(summary['agent_wall_minutes'], 'minute')} of clock time.",
        "",
        "| Project | Branches | Sessions | Turns | Minutes | First | Last |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in summary["projects"]:
        branches = ", ".join(f"`{name}`" for name in row["branches"]) or "-"
        lines.append(
            f"| {row['project']} | {branches} | {row['sessions']} | {row['turns']} "
            f"| {row['minutes']} | {row['first']} | {row['last']} |"
        )
    return "\n".join(lines) + "\n"


def default_day() -> str:
    return date.today().isoformat()
