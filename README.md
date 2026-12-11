# claude-dotfiles

Personal Claude Code configuration, kept in git so it's identical on every
machine.

## Contents

- `CLAUDE.md` — personal instructions that apply to every project, loaded
  from `~/.claude/CLAUDE.md`.
- `skills/catchup/` — the `/catchup` skill: a "get me oriented in this
  project again" report (overview, unfinished `## Status` notes, git state,
  and how to best interact with the project's output).
- `skills/gh-review/` — the `/gh-review` skill: an HTML page
  (`~/ai_projects/gh-review.html`) listing every repo in the GitHub
  account with a precis, serving options (local / github.io / Vercel etc.),
  and the most recently changed file. Needs `gh` (authenticated) and
  `python3`. Caches per machine in `~/.cache/gh-review/`, so only repos pushed
  since the last run are re-fetched.
- `skills/project-review/` — the `/project-review` skill: a whole-project
  tidy-up review (unused work, duplicates that could be merged, bad design
  patterns) across code, data, HTML, CSS and Markdown, written to
  `NOTES/project-review-YYYY-MM-DD.md` in the project. Report only. `scan.py`
  does the mechanical pass; Claude verifies and adds the judgment calls.
- `commands/benchmark.md` — the `/benchmark` command, which runs
  `scripts/benchmark.py` to record start time, duration and token use for the
  first ten prompts of a session in the project's `NOTES/BENCHMARK.md`. Needs
  `python3`.
- `scripts/mirror-tree.py` — copy a project folder layout to another
  machine. `list` (run on the source) prints every group folder and repo
  under `~/ai_projects`; `build tree.txt [--dry-run]` (run on the target)
  makes the folders and clones each `cshirky/<name>` repo into place. With
  `--ls`, `build` instead reads a saved `ls -lR` listing and makes folders
  only (add `--clone` to also clone the leaf folders). Never creates files.
  Needs `python3`, plus `gh` for cloning.
- `statusline.sh` — status line showing the current directory and git branch.
  Needs `python3`.

## Setup on a new machine

```
git clone https://github.com/cshirky/claude-dotfiles.git ~/ai_projects/claude-dotfiles
mkdir -p ~/.claude/skills ~/.claude/commands
for s in ~/ai_projects/claude-dotfiles/skills/*/; do
  ln -sfn "${s%/}" ~/.claude/skills/$(basename "$s")
done
for c in ~/ai_projects/claude-dotfiles/commands/*.md; do
  ln -sfn "$c" ~/.claude/commands/$(basename "$c")
done
ln -sfn ~/ai_projects/claude-dotfiles/CLAUDE.md ~/.claude/CLAUDE.md
```

If `~/.claude/CLAUDE.md` already exists as a regular file, the last command
overwrites it, so first copy anything you want to keep into this repo's
`CLAUDE.md`.

Each skill is linked into `~/.claude/skills/` on its own, rather than replacing
that folder with one symlink: Claude Code keeps its own synced skills in
`~/.claude/skills/synced/`, and a whole-folder link would pull those into this
(public) repo.

Then point the status line at the script in `~/.claude/settings.json`. This
step is easy to miss: `settings.json` isn't symlinked, so nothing in this repo
sets it, and without it the status line simply doesn't appear.

```json
"statusLine": { "type": "command", "command": "~/ai_projects/claude-dotfiles/statusline.sh" }
```

Restart Claude Code afterwards so it picks up the skills and status line.

**Clone to the path these instructions expect.** Every path above hardcodes
`~/ai_projects/claude-dotfiles` — the skill, command and `CLAUDE.md` links, and the
`statusLine` command. If the repo lives somewhere else, use the real path in
all of them rather than one.

A symlink to a path that doesn't exist fails in a confusing way rather than an
obvious one: a skill stays *listed* from a stale registry while `/<skill>`
reports "Unknown skill". Check the links with:

```
for l in ~/.claude/CLAUDE.md ~/.claude/skills/* ~/.claude/commands/*; do
  [ -L "$l" ] || continue
  test -e "$l" && echo "ok: $l" || echo "dangling: $l -> $(readlink "$l")"
done
```

## Adding a new skill later

Add a new folder under `skills/`, commit and push. On each other machine,
`git pull` and then link the new skill (rerunning the setup loop above is
safe):

```
ln -sfn ~/ai_projects/claude-dotfiles/skills/<name> ~/.claude/skills/<name>
```

## Per-project convention this depends on

`/catchup` looks for a `## Status` section at the bottom of a project's
`CLAUDE.md` — a few lines you leave for your future self before ending a
session: what's unfinished, what you were mid-thought on, what to look at
next. No section there just means the report says "no status notes left."
