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
  (`~/claude_projects/gh-review.html`) listing every repo in the GitHub
  account with a precis, serving options (local / github.io / Vercel etc.),
  and the most recently changed file. Needs `gh` (authenticated) and
  `python3`. Caches per machine in `~/.cache/gh-review/`, so only repos pushed
  since the last run are re-fetched.
- `skills/project-review/` — the `/project-review` skill: a whole-project
  tidy-up review (unused work, duplicates that could be merged, bad design
  patterns) across code, data, HTML, CSS and Markdown, written to
  `NOTES/project-review-YYYY-MM-DD.md` in the project. Report only. `scan.py`
  does the mechanical pass; Claude verifies and adds the judgment calls.
- `skills/supervisor/` — the `/supervisor` skill: trues up which projects
  are on which machine and converges folder names (folder = GitHub repo name,
  same relative path everywhere). Each machine writes `supervisor/<host>.json`
  here, committed and pushed so the others can compare; reports go to
  `NOTES/supervisor-YYYY-MM-DD-<host>.md`. Renames go through
  `supervisor.py rename` so `~/.claude/projects` history moves too. Needs
  `gh` (authenticated). Note: this repo is public, so the manifests expose
  project names (private repos included), hostnames and folder layout.
- `statusline.sh` — status line showing the current directory and git branch.
  Needs `python3`.

## Setup on a new machine

```
git clone https://github.com/cshirky/claude-dotfiles.git ~/claude_projects/claude-dotfiles
mkdir -p ~/.claude
ln -s ~/claude_projects/claude-dotfiles/skills ~/.claude/skills
ln -s ~/claude_projects/claude-dotfiles/CLAUDE.md ~/.claude/CLAUDE.md
```

Then point the status line at the script in `~/.claude/settings.json`. This
step is easy to miss: `settings.json` isn't symlinked, so nothing in this repo
sets it, and without it the status line simply doesn't appear.

```json
"statusLine": { "type": "command", "command": "~/claude_projects/claude-dotfiles/statusline.sh" }
```

If `~/.claude/skills` already exists and isn't a symlink, move its contents
into `~/claude_projects/claude-dotfiles/skills/` first, then create the symlink.

**Clone to the path these instructions expect.** Every path above hardcodes
`~/claude_projects/claude-dotfiles` — both symlinks and the `statusLine` command. If the repo
lives somewhere else, fix all three rather than one: point the symlinks with
`ln -sfn <repo>/skills ~/.claude/skills` and use the real path in
`settings.json`.

A symlink to a path that doesn't exist fails in a confusing way rather than an
obvious one: a skill stays *listed* from a stale registry while `/<skill>`
reports "Unknown skill". Check both links with:

```
for l in ~/.claude/skills ~/.claude/CLAUDE.md; do
  test -e "$l" && echo "ok: $l" || echo "dangling: $l -> $(readlink "$l")"
done
```

## Adding a new skill later

Add a new folder under `skills/`, commit, push, and `git pull` on the other
machines — no re-symlinking needed.

## Per-project convention this depends on

`/catchup` looks for a `## Status` section at the bottom of a project's
`CLAUDE.md` — a few lines you leave for your future self before ending a
session: what's unfinished, what you were mid-thought on, what to look at
next. No section there just means the report says "no status notes left."
