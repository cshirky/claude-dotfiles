---
description: Record the first-ten-prompt benchmark for this session (or a given session) into NOTES/BENCHMARK.md
---

Run the benchmark script, isolated from the working directory:

- If arguments were given below, treat them as a session id or transcript path:
  `python3 -I ~/ai_projects/claude-dotfiles/scripts/benchmark.py $ARGUMENTS`
- Otherwise benchmark the current session:
  `python3 -I ~/ai_projects/claude-dotfiles/scripts/benchmark.py`

The script reads the session transcript itself, so start times, end times and
token counts are exact; it updates (never duplicates) the `## Session <id>`
section of the current project's `NOTES/BENCHMARK.md`.

After running it, show me the table and point out anything notable: very long
turns, token spikes between turns, or a high cache-read ratio. If fewer than
ten prompts exist yet, say how many were recorded.