#!/usr/bin/env python3
"""Opt-in agent activity records and daily summaries."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from claude_obsidian.activity import (
    ACTIVITY_DIR,
    MAX_DAY_BYTES,
    MAX_HOOK_INPUT_BYTES,
    record_stop,
    render_markdown,
    summarize,
)

TZ = timezone(timedelta(hours=1))
SCRIPT = ROOT / "scripts/claude-obsidian.py"


def make_vault(root: Path) -> Path:
    for name in (".obsidian", "wiki", ".raw", ".vault-meta"):
        (root / name).mkdir(parents=True, exist_ok=True)
    return root


def make_project(root: Path, branch: str | None = "main") -> Path:
    root.mkdir(parents=True)
    if branch:
        (root / ".git").mkdir()
        (root / ".git/HEAD").write_text(f"ref: refs/heads/{branch}\n", encoding="utf-8")
    return root


def payload(project: Path, session: str = "s1", **extra: str) -> bytes:
    return json.dumps({"session_id": session, "cwd": str(project), "hook_event_name": "Stop", **extra}).encode()


def env_for(vault: Path, enabled: bool = True) -> dict[str, str]:
    env = {"CLAUDE_OBSIDIAN_VAULT": str(vault)}
    if enabled:
        env["CLAUDE_OBSIDIAN_ACTIVITY_LOG"] = "1"
    return env


def at(hour: int, minute: int) -> datetime:
    return datetime(2026, 11, 18, hour, minute, tzinfo=TZ)


def day_file(vault: Path) -> Path:
    return vault / ACTIVITY_DIR / "2026-11-18.jsonl"


def test_recording_is_off_without_opt_in() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        assert not record_stop(payload(project), environ=env_for(vault, enabled=False), now=at(9, 0))
        assert not (vault / ACTIVITY_DIR).exists()


def test_record_holds_only_minimal_fields() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "secret-client", branch="feat/x")
        raw = payload(project, session="raw-session-id", prompt="PROMPT_SENTINEL", transcript_path="/tmp/t.jsonl")
        assert record_stop(raw, environ=env_for(vault), now=at(9, 0))
        line = day_file(vault).read_text(encoding="utf-8")
        record = json.loads(line)
        assert set(record) == {"schema", "ts", "session", "project", "branch"}
        assert record["project"] == "secret-client"
        assert record["branch"] == "feat/x"
        assert record["session"] != "raw-session-id" and len(record["session"]) == 16
        assert "PROMPT_SENTINEL" not in line and "/tmp" not in line and td not in line


def test_worktree_git_file_and_missing_git_are_supported() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        gitdir = Path(td) / "gitdir"
        gitdir.mkdir()
        (gitdir / "HEAD").write_text("ref: refs/heads/wt-branch\n", encoding="utf-8")
        worktree = make_project(Path(td) / "wt", branch=None)
        (worktree / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
        plain = make_project(Path(td) / "plain", branch=None)
        assert record_stop(payload(worktree), environ=env_for(vault), now=at(9, 0))
        assert record_stop(payload(plain, session="s2"), environ=env_for(vault), now=at(9, 1))
        records = [json.loads(line) for line in day_file(vault).read_text().splitlines()]
        assert records[0]["branch"] == "wt-branch"
        assert "branch" not in records[1]


def test_bad_input_is_ignored() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        env = env_for(vault)
        for raw in (b"", b"not json", b"[]", b'{"cwd": 1}', json.dumps({"cwd": str(project)}).encode(), b" " * (MAX_HOOK_INPUT_BYTES + 1)):
            assert not record_stop(raw, environ=env, now=at(9, 0)), raw[:40]
        assert not day_file(vault).exists()


def test_refuses_symlinked_activity_directory_and_missing_meta() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        elsewhere = Path(td) / "elsewhere"
        elsewhere.mkdir()
        (vault / ACTIVITY_DIR).symlink_to(elsewhere, target_is_directory=True)
        assert not record_stop(payload(project), environ=env_for(vault), now=at(9, 0))
        assert list(elsewhere.iterdir()) == []

        bare = Path(td) / "bare"
        for name in (".obsidian", "wiki", ".raw"):
            (bare / name).mkdir(parents=True)
        assert not record_stop(payload(project), environ=env_for(bare), now=at(9, 0))
        assert not (bare / ".vault-meta").exists()


def test_refuses_symlinked_day_file() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        (vault / ACTIVITY_DIR).mkdir()
        target = Path(td) / "target.txt"
        target.write_text("", encoding="utf-8")
        day_file(vault).symlink_to(target)
        assert not record_stop(payload(project), environ=env_for(vault), now=at(9, 0))
        assert target.read_text() == ""


def test_day_file_is_bounded() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        (vault / ACTIVITY_DIR).mkdir()
        day_file(vault).write_bytes(b"x" * (MAX_DAY_BYTES - 10))
        assert not record_stop(payload(project), environ=env_for(vault), now=at(9, 0))
        assert day_file(vault).stat().st_size == MAX_DAY_BYTES - 10


def test_project_config_cannot_route_records_to_an_outside_vault() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        (project / ".claude-obsidian.json").write_text(
            json.dumps({"schema": "claude-obsidian.workspace.v1", "role": "project", "vault": str(vault)}),
            encoding="utf-8",
        )
        env = {"CLAUDE_OBSIDIAN_ACTIVITY_LOG": "1"}
        assert not record_stop(payload(project), environ=env, now=at(9, 0))
        assert not (vault / ACTIVITY_DIR).exists()


def test_summary_groups_sessions_spans_and_parallel_time() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        alpha = make_project(Path(td) / "alpha", branch="main")
        beta = make_project(Path(td) / "beta", branch="feat/b")
        env = env_for(vault)
        # alpha session 1: 09:00-09:20, then a 40-minute gap, then 10:00-10:10
        for moment in (at(9, 0), at(9, 10), at(9, 20), at(10, 0), at(10, 10)):
            assert record_stop(payload(alpha, "a1"), environ=env, now=moment)
        # beta runs in parallel 09:05-09:15
        for moment in (at(9, 5), at(9, 15)):
            assert record_stop(payload(beta, "b1"), environ=env, now=moment)
        with day_file(vault).open("a", encoding="utf-8") as handle:
            handle.write("garbage\n{}\n")

        summary = summarize(vault, "2026-11-18")
        assert summary["agent_sessions"] == 2
        assert summary["agent_turns"] == 7
        assert summary["agent_projects"] == ["alpha", "beta"]
        alpha_row, beta_row = summary["projects"]
        assert alpha_row["project"] == "alpha"
        assert alpha_row["minutes"] == 21 + 11
        assert alpha_row["first"] == "08:59" and alpha_row["last"] == "10:10"
        assert beta_row["minutes"] == 11 and beta_row["branches"] == ["feat/b"]
        assert summary["agent_minutes"] == 43
        # beta is inside alpha's first span, so clock time is alpha's alone
        assert summary["agent_wall_minutes"] == 32

        markdown = render_markdown(summary)
        assert markdown.startswith("## Agent activity\n")
        assert "| alpha | `main` | 1 | 5 | 32 | 08:59 | 10:10 |" in markdown
        assert "2 sessions, 7 turns, 43 agent minutes across 32 minutes of clock time." in markdown


def test_summary_of_an_empty_day() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        summary = summarize(vault, "2026-11-18")
        assert summary["agent_turns"] == 0 and summary["projects"] == []
        assert "No agent turns were recorded." in render_markdown(summary)
        try:
            summarize(vault, "../etc")
        except ValueError:
            pass
        else:
            raise AssertionError("an unsafe date must be rejected")


def clean_env(**extra: str) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("CLAUDE_OBSIDIAN_")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update(extra)
    return env


def test_stop_hook_script_records_silently_and_cli_summarizes() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        env = clean_env(CLAUDE_OBSIDIAN_ACTIVITY_LOG="1", CLAUDE_OBSIDIAN_VAULT=str(vault))
        for _ in range(2):
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "hook", "stop"],
                cwd=project, env=env, input=payload(project).decode(), capture_output=True, text=True, timeout=10,
            )
            assert result.returncode == 0, result.stderr
            assert result.stdout == "" and result.stderr == ""
        files = list((vault / ACTIVITY_DIR).glob("*.jsonl"))
        assert len(files) == 1 and len(files[0].read_text().splitlines()) == 2

        day = files[0].stem
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "activity", "summary", "--vault", str(vault), "--date", day],
            cwd=td, env=clean_env(), capture_output=True, text=True, timeout=10, check=True,
        )
        summary = json.loads(result.stdout)
        assert summary["agent_turns"] == 2 and summary["agent_projects"] == ["proj"]


def test_stop_hook_without_opt_in_does_not_read_or_write() -> None:
    with tempfile.TemporaryDirectory() as td:
        vault = make_vault(Path(td) / "vault")
        project = make_project(Path(td) / "proj")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "hook", "stop"],
            cwd=project, env=clean_env(CLAUDE_OBSIDIAN_VAULT=str(vault)), input=payload(project).decode(),
            capture_output=True, text=True, timeout=10,
        )
        assert result.returncode == 0 and result.stdout == ""
        assert not (vault / ACTIVITY_DIR).exists()


def main() -> None:
    for name, function in sorted(globals().items()):
        if name.startswith("test_") and callable(function):
            function()
            print(f"PASS {name}")


if __name__ == "__main__":
    main()
