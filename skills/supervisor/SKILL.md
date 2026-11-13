---
name: supervisor
description: True up which GitHub projects are on which of the user's machines, and converge folder names and layout so every machine uses the same paths and every project folder is named after its GitHub repo. Records this machine's projects in claude-dotfiles/supervisor/<host>.json (pushed so other machines can see it), compares all machines, writes NOTES/supervisor-DATE-HOST.md, and offers renames. Use when the user runs /supervisor or asks what projects are on which machine, or to sync, align or tidy project folder names across machines.
---

# supervisor

The mechanical work is done by `supervisor.py`, which sits next to this file.
Run it as `python3 ~/.claude/skills/supervisor/supervisor.py <subcommand>`.
Your job is judgment: proposing the convention, the action list, and doing
the actions the user approves.

**The convention to converge on:** each project lives at the same relative
path under `~/claude_projects` on every machine, and the folder's name is
exactly the GitHub repo's name, including case and `-` vs `_`. GitHub is the
source of truth: rename the folder to match the repo, never the reverse,
unless the user asks to rename the repo.

Group folders (like `Museums/` or `NYU/` holding several repos) are allowed,
as long as every machine uses the same ones. Whether to keep or flatten them
is the user's call. Recommend one way in the report, and don't flatten
without asking.

Pass `--root <path>` to every subcommand if this machine keeps projects
somewhere other than `~/claude_projects`.

## 1. Scan this machine

```
python3 ~/.claude/skills/supervisor/supervisor.py scan
```

This pulls claude-dotfiles, walks the root three levels deep, and records
each repo's path, origin and other remotes, branch, and its uncommitted,
unpushed and stashed counts. It resolves each remote against GitHub, which
follows renames, so stale origins show up. It also records folders not under
git, group folders, and `~/.claude/projects` history folders whose project
path no longer exists. It writes `supervisor/<host>.json` in claude-dotfiles.

If `pulled_dotfiles` is false, say so: the other machines' manifests may be
out of date.

## 2. Compare and write the report

```
python3 ~/.claude/skills/supervisor/supervisor.py report
```

This prints findings as JSON and writes
`<dotfiles>/NOTES/supervisor-YYYY-MM-DD-<host>.md`. The file contains a
repo × machine presence table and one section per finding type. A manifest
in `stale_manifests` is more than 14 days old. Treat its rows as possibly
out of date and say so.

Then replace the `<!-- recommendations -->` line in that file with:

1. `## Proposed convention`: two to four lines. Flat layout or which group
   folders, based on what the machines already do. Call out any root that
   differs.
2. `## Actions`: a numbered list, safest first. Each item has the exact
   command to run or the reason it needs the user's decision:
   - **Renames with no unsaved work**: `rename OLD NEW`, adding
     `--set-remote OWNER/NAME` when the origin is stale (renamed on GitHub).
   - **Renames with unsaved work**: same command, flagged. A folder rename
     doesn't lose work, but say so anyway so the user knows.
   - **Duplicate clones**: say which copy looks primary (newer commits,
     conventional path), what unsaved work the other one has, and what has
     to be committed or pushed before it could go. Never propose deleting a
     copy that has uncommitted, unpushed or stashed work.
   - **Origin gone**: if another remote exists (the report names it),
     propose making it origin. Otherwise ask whether to create the repo.
   - **Orphaned Claude history**: match each orphan name to the current
     folder it most likely belonged to (for example, `getty` →
     `Museums/getty`, `NYU-apa` → `NYU/apa_nyu`), and propose
     `adopt ORPHAN PATH`. Skip an orphan that has no plausible match.
   - **Folders not under git**: suggest `git init` plus `gh repo create`, or
     moving the files into `scratch/`, or leaving it. Empty folders can just
     be removed.
   - **Missing on this machine**: `git clone` into the conventional path,
     only if the user wants that project here.

## 3. Tell the user

In the terminal, give:
1. One line: machines compared, repos on this machine, number of findings.
2. The report path as a full path.
3. The top three to five actions, in plain words.

Don't paste the whole report.

## 4. Do what the user approves

Ask which actions to apply. Use AskUserQuestion with `multiSelect` when there
are several. Then:

- Folder moves: `supervisor.py rename OLD NEW [--set-remote OWNER/NAME]`
  (paths relative to the root). It refuses when the target exists or the
  current session is inside the folder. It moves the project's
  `~/.claude/projects` history and memory with it, and removes group folders
  the move leaves empty. Don't use plain `mv`, because that strands the
  Claude history.
- History: `supervisor.py adopt ORPHAN PATH`. It refuses if the project
  already has a history folder. Tell the user that case needs a manual
  merge.
- Remotes: `git -C <path> remote set-url origin …`, or rename remotes with
  `git remote rename`.
- Clones: `git clone https://github.com/OWNER/NAME.git <root>/<path>`.

Never do any of these without the user explicitly approving that item:
delete a folder, discard or stash work, rename, create or delete a GitHub
repo, or push to a project repo.

After making changes, run `scan` and `report` again so the manifest and
report match the new state.

## 5. Publish

```
python3 ~/.claude/skills/supervisor/supervisor.py publish
```

This commits only `supervisor/<host>.json` and `NOTES/supervisor-*` in
claude-dotfiles, then pulls with rebase and pushes. Running /supervisor
counts as approval for this step. Other machines pick it up on their next
`scan`.

claude-dotfiles is a **public** repo, so the manifest exposes project
names, including private repos, plus the hostname and folder layout. The
user chose this. Don't add anything more sensitive to the manifest.
