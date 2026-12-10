#!/usr/bin/env python3
"""Benchmark the first N prompts of a Claude Code session.

Reads a session transcript (JSONL) and records, for each of the first N
user-typed prompts: the turn's start time, end time, duration, and token
use (input / output / cache-read / cache-creation). Results are written to
NOTES/BENCHMARK.md in the target project — one markdown section per session,
updated in place when a session is benchmarked again.

Usage:
  benchmark.py                      # current session (CLAUDE_CODE_SESSION_ID), project = cwd
  benchmark.py <session-id>         # any session id (searched across projects)
  benchmark.py <path/to/x.jsonl>    # any transcript file
  benchmark.py --limit 5 --out FILE # override prompt count / output file
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_LIMIT = 10


def find_transcript(arg: str | None) -> Path:
    """Resolve the argument (or the current session) to a transcript path."""
    if arg and Path(arg).is_file():
        return Path(arg)

    projects = Path.home() / ".claude" / "projects"
    session_id = arg or os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session_id:
        sys.exit("no session id given and CLAUDE_CODE_SESSION_ID is not set")

    # Prefer the project directory matching the current working directory.
    candidates: list[Path] = []
    cwd_slug = re.sub(r"[/\.]", "-", str(Path.cwd()))
    preferred = projects / cwd_slug / f"{session_id}.jsonl"
    if preferred.is_file():
        return preferred
    candidates = list(projects.glob(f"*/{session_id}.jsonl"))
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        sys.exit(f"no transcript found for session {session_id}")
    sys.exit("session id matches multiple transcripts; pass the .jsonl path")


def parse_transcript(path: Path, limit: int) -> list[dict]:
    """Return one record per human-typed prompt, up to `limit`."""
    prompts: list[dict] = []  # {start, end, tokens, text}
    current: dict | None = None
    try:
        with path.open() as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                etype = entry.get("type")
                ts = entry.get("timestamp")

                is_human_prompt = (
                    etype == "user"
                    and not entry.get("isSidechain")
                    and (entry.get("origin") or {}).get("kind") == "human"
                )
                if is_human_prompt:
                    if len(prompts) >= limit:
                        break
                    content = (entry.get("message") or {}).get("content")
                    if isinstance(content, str):
                        text = content
                    elif isinstance(content, list):
                        text = " ".join(
                            b.get("text", "")
                            for b in content
                            if isinstance(b, dict) and b.get("type") == "text"
                        )
                    else:
                        text = ""
                    current = {
                        "start": ts,
                        "end": None,
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "cache_read_tokens": 0,
                        "cache_creation_tokens": 0,
                        "text": text,
                    }
                    prompts.append(current)
                    continue

                # Assistant entries belong to the open turn; skip sidechains.
                if etype == "assistant" and current is not None and not entry.get("isSidechain"):
                    usage = (entry.get("message") or {}).get("usage") or {}
                    current["input_tokens"] += usage.get("input_tokens", 0) or 0
                    current["output_tokens"] += usage.get("output_tokens", 0) or 0
                    current["cache_read_tokens"] += usage.get("cache_read_input_tokens", 0) or 0
                    current["cache_creation_tokens"] += usage.get("cache_creation_input_tokens", 0) or 0
                    current["end"] = ts or current["end"]
    except OSError as e:
        sys.exit(f"cannot read {path}: {e}")

    # Close the final turn at the last transcript timestamp.
    if prompts:
        last = prompts[-1]
        if last["end"] is None:
            last["end"] = last["start"]
    return prompts


def iso_to_dt(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def fmt_duration(start: str | None, end: str | None) -> str:
    a, b = iso_to_dt(start), iso_to_dt(end)
    if not a or not b:
        return "—"
    secs = (b - a).total_seconds()
    if secs < 60:
        return f"{secs:.0f}s"
    return f"{secs / 60:.1f}m"


def fmt_time(ts: str | None) -> str:
    dt = iso_to_dt(ts)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S") if dt else "—"


def section_for_session(session_id: str, prompts: list[dict], transcript: Path) -> str:
    lines = [
        f"## Session {session_id[:8]} — benchmarked {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        f"Transcript: `{transcript}`  ",
        f"Prompts recorded: {len(prompts)}",
        "",
        "| Turn | Start (UTC) | End (UTC) | Duration | Input tok | Output tok | Cache read tok | Prompt |",
        "|-----:|-------------|-----------|----------|----------:|-----------:|---------------:|--------|",
    ]
    for i, p in enumerate(prompts, 1):
        text = p["text"].replace("\n", " ").replace("|", "\\|")
        if len(text) > 60:
            text = text[:57] + "…"
        lines.append(
            f"| {i} | {fmt_time(p['start'])} | {fmt_time(p['end'])} | {fmt_duration(p['start'], p['end'])} "
            f"| {p['input_tokens']:,} | {p['output_tokens']:,} | {p['cache_read_tokens']:,} | {text} |"
        )
    totals = (
        sum(p["input_tokens"] for p in prompts),
        sum(p["output_tokens"] for p in prompts),
        sum(p["cache_read_tokens"] for p in prompts),
    )
    lines.append("")
    lines.append(
        f"Totals for these {len(prompts)} turns — input: {totals[0]:,}, output: {totals[1]:,}, cache read: {totals[2]:,}"
    )
    lines.append("")
    return "\n".join(lines)


def update_benchmark_md(out_path: Path, session_id: str, section: str) -> None:
    """Replace the section for this session id, keep the others, append if new."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = out_path.read_text() if out_path.is_file() else ""
    # Drop any previous section for this session (from its header to the next
    # section header or end of file), then append the fresh one.
    marker = re.escape(f"## Session {session_id[:8]}")
    text = re.sub(rf"(?ms)^{marker}.*?(?=^## |\Z)", "", text)
    text = text.rstrip("\n")
    text = (text + "\n\n" if text.strip() else "") + section + "\n"
    out_path.write_text(text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("session", nargs="?", help="session id or transcript path (default: current session)")
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help=f"prompts to record (default {DEFAULT_LIMIT})")
    ap.add_argument("--out", type=Path, default=None, help="BENCHMARK.md path (default: <cwd>/NOTES/BENCHMARK.md)")
    args = ap.parse_args()

    transcript = find_transcript(args.session)
    session_id = transcript.stem
    prompts = parse_transcript(transcript, args.limit)
    if not prompts:
        sys.exit(f"no human-typed prompts found in {transcript}")

    out_path = args.out or Path.cwd() / "NOTES" / "BENCHMARK.md"
    section = section_for_session(session_id, prompts, transcript)
    update_benchmark_md(out_path, session_id, section)

    print(f"session {session_id[:8]}: recorded {len(prompts)} prompt turn(s) -> {out_path}")
    print(section)


if __name__ == "__main__":
    main()