# Personal Claude Code instructions

Applies to every project. Kept in git so it's identical on every machine — see
`README.md` for the symlink that puts this in `~/.claude/`.

## Report local servers as full, clickable URLs

When reporting that a dev server — or anything else serving locally — is
running, print the complete URL, not just the port:

```
yes:  http://localhost:3000
no:   running on port 3000
no:   localhost:3000
```

Terminals linkify a complete URL, so a full one is a single click instead of
something to retype or assemble by hand.

- Link the specific page when there is an obvious one to look at:
  `http://localhost:3000/institutions` rather than the bare root.
- This covers any locally served thing, not just Next/Vite: `python3 -m
  http.server`, Storybook, a preview build, a served HTML file, a docs site.
- Hand over the `localhost` address rather than the LAN/network one the dev
  server also prints. Mention the network address only when I need to reach it
  from another device.
- Same rule for non-local URLs worth clicking — a deploy, a PR, a dashboard.
  Print the whole `https://…`, never a bare domain or a description of where
  to find it.

## Keep names consistent across repos, skills, files and folders

When a repo, skill, script, output file or folder names the same thing, use
the same name for all of them. Don't ask first: rename to match and mention
it in the summary.

```
yes:  skill /project-review → skills/project-review/ → NOTES/project-review-2026-11-03.md
no:   skill /project-review writing NOTES/code-review-2026-11-03.md
```

- When something gets renamed, carry the new name through everything
  derived from it (folders, scripts, cache paths, output files, README
  lines) in the same change.
- Follow the existing separator style of the thing being matched (`-` vs
  `_`) unless a tool forbids it, and say so if one does.

## Every project has a synced NOTES/ folder

Each project repo has a `NOTES/` folder at its root for notes, reviews and
reports, such as `/project-review` output. Keep it committed and pushed like
the code, never left untracked or gitignored.

- If a local repo has no `NOTES/`, create it (with a `.gitkeep` so git
  tracks it while it's empty) as soon as you notice, e.g. right after a
  clone or pull, without asking. Mention it in the summary.
- When committing or pushing, include new or changed files under `NOTES/`
  rather than leaving them as untracked leftovers.

## Save the prompt that starts a project in NOTES/prompt.md

When a session starts a new project (an empty folder, a fresh repo, or a
request to build something that doesn't exist yet), save my opening request
to `NOTES/prompt.md` without asking:

```markdown
# Original prompt

The request that started this project, given to Claude Code (<model>):

> <my request, verbatim, typos included>
```

- Quote it exactly; don't tidy or summarize it.
- If `NOTES/prompt.md` already exists, leave it alone. Later requests are
  not the original prompt.
- Commit it with the project's first commit, and mention in the summary
  that it was saved.

## `pull` in an empty folder means clone

If I say `pull` (or similar) in an empty folder that isn't a git repo, clone
`cshirky/<folder-name>` from GitHub into that folder (`gh repo clone
cshirky/<name> .`). Don't ask first. If no repo has that exact name, scan my
GitHub repos and propose near matches for me to confirm before cloning.

## Test cases for Wikipedia work

Never use my own name (Clay Shirky) as a test case, example page, or sample
URL for anything Wikipedia related. Pick another subject.

## New GitHub repos are public by default

When creating a GitHub repo for me (`gh repo create` or similar), make it
public unless I explicitly say it should be private. Don't ask first.

Before any push, to a new repo or an existing one, check what's about to go
up for keys and secrets: API keys, tokens, passwords, private keys,
`.env` files, credentials JSON, keystores, connection strings with
passwords. Check the committed history being pushed, not just the working
tree. If you find any, stop and warn me before pushing, saying what the
secret is and which file and commit it's in.

```
yes:  gh repo create cshirky/foo --public --source . --push
no:   gh repo create cshirky/foo --private ...   (unless I asked for private)
```

## Benchmark the first ten prompts of every session

Each project's `NOTES/BENCHMARK.md` records the first ten user-typed prompts
of a session, with per-turn start time, end time, duration and token use
(input / output / cache-read). The data comes from the session transcript, so
times and token counts are exact — never estimate them by hand.

- Produce or refresh it by running `python3 -I
  ~/ai_projects/claude-dotfiles/scripts/benchmark.py` (no arguments = current
  session, cwd = project). It updates the `## Session <id>` section in place;
  re-running never duplicates.
- Run it after my tenth user prompt in a session, and mention in the summary
  that `NOTES/BENCHMARK.md` was written. Fewer than ten prompts? Record what
  exists and say how many.
- `/benchmark` does the same on demand for the current session, or for a
  session id / transcript path given as arguments (`commands/benchmark.md`).
- Include `NOTES/BENCHMARK.md` in commits like other `NOTES/` files.
