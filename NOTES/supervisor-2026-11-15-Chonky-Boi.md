# Supervisor report — 2026-11-15

Run on **Chonky-Boi**. Machines with a manifest: **Chonky-Boi** (scanned 2026-11-15, root `~/claude_projects`), **clay-Framework** (scanned 2026-11-13, root `~/claude_projects`).

## Proposed convention

- Keep group folders, using clay-Framework's names: `Museums/` and `NYU/`. Everything else sits flat under `~/claude_projects`. Both machines use that root.
- Chonky-Boi's `Museum/` (singular) becomes `Museums/`.
- `NYU/EPSTEIN_STORAGE/` only holds a second clone of `cshirky/epstein`. Retire it once that copy's work is saved, rather than keeping it as a group.

## Actions

Commands are `S=~/.claude/skills/supervisor/supervisor.py`, run as `python3 $S …` on the machine named.

**Chonky-Boi**

1. ✅ Done 2026-11-15. Removed the empty `Museum/studio_museum/` tree (it holds only the empty folders `artist_wiki/` and `museum_flashcards/`): `rm -r ~/claude_projects/Museum/studio_museum`
2. ✅ Done. `rename Museum/getty Museums/getty_game`
3. ✅ Done. `rename Museum/moma Museums/moma`. Flag: 1 unpushed commit. The move keeps it, but push it at some point.
4. Unsaved work to review (no rename needed): `college-dashboard` has 2 uncommitted files on branch `Carnegie-Data`. `higher-ed-database` has 10 uncommitted files and 1 unpushed commit.
5. Missing here, clone only if wanted: `Museums/grey`, `Museums/museum_flashcards`, `Museums/artist_wiki`, `NYU/apa_nyu`, `NYU/epstein`, `NYU/nyu-redteam-vulns`, `comparators` (see 13), `laurels`, `scratch`, `superpowers`.

**clay-Framework** (run there; adopt orphaned history *before* the renames so `rename` carries it along)

6. Adopt orphaned Claude history:
   - `adopt NYU-apa NYU/apa_nyu`
   - `adopt epstein-playwright NYU/epstein_playwright`
   - `adopt epstein NYU/EPSTEIN_STORAGE/epstein`
   - `adopt getty Museums/getty`
   - `adopt museum-flashcards Museums/museum_flashcards`
   - `adopt studio-museum-artists-wikipedia Museums/studio_museum`
   - `adopt vulns NYU/vulns`
   - `college-database`: probably `higher-ed-database`, but that's a guess. Confirm first.
7. Renames with no unsaved work:
   - `rename Museums/getty Museums/getty_game`
   - `rename Museums/studio_museum Museums/artist_wiki`
   - `rename NYU/vulns NYU/nyu-redteam-vulns`
   - `rename ipeds-college-dashboard laurels --set-remote dimatosj/laurels` (renamed on GitHub; the origin is stale)
8. Duplicate `claude-dotfiles`: `claude-dotfiles/` is primary (newer, and the conventional path). `dotfiles/` has 1 uncommitted file. Copy or commit it into the primary, then `dotfiles/` can go. Also check `~/.claude/skills`, `~/.claude/CLAUDE.md` and the `statusLine` path in `settings.json` all point at `~/claude_projects/claude-dotfiles` (Chonky-Boi had stale paths).
9. Duplicate `epstein`: `NYU/epstein_playwright` is primary (newer commit). It has 15 uncommitted files and the other copy has 5, both on branch `epstein_playwright`. Commit or push both, compare them, then retire `NYU/EPSTEIN_STORAGE/epstein`. After that: `rename NYU/epstein_playwright NYU/epstein`. Flag: 15 uncommitted files, kept by the move.
10. `claude-dotfiles/` has 3 uncommitted files, and `scratch/` has 2. Commit or discard them.
11. Folders not under git: `diff_students/` (5 files, last change 2026-03-17): `git init` + `gh repo create`, or move it into `scratch/`. `discord/` (1 file): move it into `scratch/`. `studio_museum/` (empty): remove it.
12. `college-dashboard` has 1 uncommitted file on branch `Scatterplot`.
13. `comparators`: origin `cshirky/comparators` no longer exists. The `vercel` remote points at `cshirky/comparator_vercel`. Proposed: `git remote remove origin && git remote rename vercel origin`, then `rename comparators comparator_vercel` to match. Or recreate `cshirky/comparators`. Your call.

## What's on which machine

| Repo | Chonky-Boi | clay-Framework |
|---|---|---|
| cshirky/apa_nyu | — | `NYU/apa_nyu` |
| cshirky/artist_wiki | — | `Museums/studio_museum` |
| cshirky/claude-dotfiles | `claude-dotfiles` | `claude-dotfiles`<br>`dotfiles` |
| cshirky/college-dashboard | `college-dashboard` | `college-dashboard` |
| cshirky/comparators | — | `comparators` |
| cshirky/epstein | — | `NYU/epstein_playwright`<br>`NYU/EPSTEIN_STORAGE/epstein` |
| cshirky/getty_game | `Museums/getty_game` | `Museums/getty` |
| cshirky/grey | — | `Museums/grey` |
| cshirky/higher-ed-database | `higher-ed-database` | `higher-ed-database` |
| cshirky/moma | `Museums/moma` | `Museums/moma` |
| cshirky/museum_flashcards | — | `Museums/museum_flashcards` |
| cshirky/nyu-redteam-vulns | — | `NYU/vulns` |
| cshirky/scratch | — | `scratch` |
| dimatosj/laurels | — | `ipeds-college-dashboard` |
| obra/superpowers | — | `superpowers` |

Group folders (folders that only hold repos): **Chonky-Boi**: `Museums`; **clay-Framework**: `Museums`, `NYU`, `NYU/EPSTEIN_STORAGE`

## Folder name ≠ GitHub repo name

- **clay-Framework** `dotfiles` → `claude-dotfiles` (cshirky/claude-dotfiles) ⚠ 1 uncommitted
- **clay-Framework** `ipeds-college-dashboard` → `laurels` (dimatosj/laurels)
- **clay-Framework** `Museums/getty` → `Museums/getty_game` (cshirky/getty_game)
- **clay-Framework** `Museums/studio_museum` → `Museums/artist_wiki` (cshirky/artist_wiki)
- **clay-Framework** `NYU/epstein_playwright` → `NYU/epstein` (cshirky/epstein) ⚠ 15 uncommitted
- **clay-Framework** `NYU/vulns` → `NYU/nyu-redteam-vulns` (cshirky/nyu-redteam-vulns)

## Repo renamed on GitHub (origin URL is stale)

- **clay-Framework** `ipeds-college-dashboard`: origin `dimatosj/ipeds-college-dashboard` is now `dimatosj/laurels`

## Duplicate clones on one machine

- **clay-Framework** cshirky/claude-dotfiles: `claude-dotfiles` (main, last commit 2026-11-07, ⚠ 3 uncommitted); `dotfiles` (main, last commit 2026-09-06, ⚠ 1 uncommitted)
- **clay-Framework** cshirky/epstein: `NYU/epstein_playwright` (epstein_playwright, last commit 2026-03-10, ⚠ 15 uncommitted); `NYU/EPSTEIN_STORAGE/epstein` (epstein_playwright, last commit 2026-03-08, ⚠ 5 uncommitted)

## Same repo, different paths across machines

- cshirky/claude-dotfiles: **Chonky-Boi** `claude-dotfiles`; **clay-Framework** `claude-dotfiles`, `dotfiles`
- cshirky/getty_game: **Chonky-Boi** `Museums/getty_game`; **clay-Framework** `Museums/getty`

## No GitHub repo behind it

- **clay-Framework** `comparators`: origin gone (cshirky/comparators); also remote `vercel` → cshirky/comparator_vercel

## Folders not under git

- **clay-Framework** `diff_students/` — 5 files, newest 2026-03-17
- **clay-Framework** `discord/` — 1 files, newest 2026-07-20
- **clay-Framework** `studio_museum/` — empty

## Clones of other people's repos

- **clay-Framework** `ipeds-college-dashboard` (dimatosj/laurels)
- **clay-Framework** `superpowers` (obra/superpowers)

## Unsaved work (settle before moving or removing)

- **Chonky-Boi** `claude-dotfiles` on main: 2 uncommitted
- **Chonky-Boi** `college-dashboard` on Carnegie-Data: 2 uncommitted
- **Chonky-Boi** `higher-ed-database` on main: 10 uncommitted, 1 unpushed
- **Chonky-Boi** `Museums/moma` on main: 1 unpushed
- **clay-Framework** `claude-dotfiles` on main: 3 uncommitted
- **clay-Framework** `college-dashboard` on Scatterplot: 1 uncommitted
- **clay-Framework** `dotfiles` on main: 1 uncommitted
- **clay-Framework** `NYU/epstein_playwright` on epstein_playwright: 15 uncommitted
- **clay-Framework** `NYU/EPSTEIN_STORAGE/epstein` on epstein_playwright: 5 uncommitted
- **clay-Framework** `scratch` on main: 2 uncommitted

## Present on some machines, missing on others

- cshirky/comparators: on clay-Framework; missing on Chonky-Boi
- dimatosj/laurels: on clay-Framework; missing on Chonky-Boi
- cshirky/grey: on clay-Framework; missing on Chonky-Boi
- cshirky/museum_flashcards: on clay-Framework; missing on Chonky-Boi
- cshirky/artist_wiki: on clay-Framework; missing on Chonky-Boi
- cshirky/apa_nyu: on clay-Framework; missing on Chonky-Boi
- cshirky/epstein: on clay-Framework; missing on Chonky-Boi
- cshirky/nyu-redteam-vulns: on clay-Framework; missing on Chonky-Boi
- cshirky/scratch: on clay-Framework; missing on Chonky-Boi
- obra/superpowers: on clay-Framework; missing on Chonky-Boi

## Claude history for folders that no longer exist

- **clay-Framework**: `NYU-apa`, `college-database`, `epstein`, `epstein-playwright`, `getty`, `museum-flashcards`, `studio-museum-artists-wikipedia`, `vulns`

## On GitHub, cloned on no machine

14 unarchived repos: ExplainThisToMe, PostcardsFromTheNow, Recipes, SimpleMapping, ai_nutrition_label, domify, learning-flask, meatspace-chat, meatspace-links, occupyhongkong, petulant-computing-machine, readWikiHistory, school_comparisons, wikipedia-networks

