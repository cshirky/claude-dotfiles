#!/usr/bin/env python3
"""True up which GitHub projects live on which machine.

Each machine records what is under its projects root in
<claude-dotfiles>/supervisor/<host>.json, which is committed and pushed so
every machine can read every other machine's list.

Subcommands:
  scan [--root R] [--host H]      Pull claude-dotfiles, inventory this
                                  machine, resolve each remote against GitHub
                                  (catching repos renamed or deleted there),
                                  and write this machine's manifest.
  report [--out P]                Compare all manifests with GitHub, print
                                  findings JSON, and write the Markdown report
                                  (default <dotfiles>/NOTES/supervisor-DATE-HOST.md).
  rename OLD NEW [--set-remote O/N]
                                  Move a project folder (paths relative to the
                                  root), carry its ~/.claude/projects history
                                  and memory along, and optionally point
                                  origin at the canonical GitHub repo.
  adopt ORPHAN PATH               Move a leftover ~/.claude/projects folder
                                  (named as in the report, e.g. `getty`) onto
                                  the project folder it belonged to.
  publish                         Commit and push this machine's manifest and
                                  its supervisor reports (nothing else).

Needs: git, gh (authenticated), python3.
"""
import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

OWNER = "cshirky"
DEFAULT_ROOT = "~/claude_projects"
MAX_DEPTH = 3            # how deep under the root to look for repos
SKIP = {"node_modules", "venv", ".venv", "__pycache__", "dist", "build"}
HERE = os.path.dirname(os.path.realpath(__file__))
DOTFILES = os.path.dirname(os.path.dirname(HERE))   # <dotfiles>/skills/supervisor
STATE = os.path.join(DOTFILES, "supervisor")
CLAUDE_PROJECTS = os.path.expanduser("~/.claude/projects")


def host_name(args):
    return (args.host or socket.gethostname().split(".")[0]).strip()


def run(*cmd, cwd=None, timeout=60):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return 1, "", str(e)


def git(path, *args):
    code, out, _ = run("git", "-C", path, *args)
    return out if code == 0 else None


def enc(path):
    """Claude Code's folder name for a project in ~/.claude/projects."""
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(path))


def parse_remote(url):
    """'owner/name' for a GitHub URL, the URL itself for anything else."""
    if not url:
        return None
    m = re.match(r"(?:https?://|ssh://)?(?:[^@/]+@)?github\.com[:/]([^/]+)/(.+?)(?:\.git)?/?$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else url


# ---------------------------------------------------------------- scan

def walk(root):
    """Return (repos, groups, loose): relative paths of git repos, of folders
    that only hold repos, and of folders with no repo in them at all."""
    repos, groups, loose = [], [], []

    def visit(rel, depth):
        full = os.path.join(root, rel) if rel else root
        if rel and os.path.exists(os.path.join(full, ".git")):
            repos.append(rel)
            return True
        if depth >= MAX_DEPTH:
            return False
        try:
            kids = sorted(e for e in os.listdir(full)
                          if not e.startswith(".") and e not in SKIP
                          and os.path.isdir(os.path.join(full, e))
                          and not os.path.islink(os.path.join(full, e)))
        except OSError:
            return False
        found = [visit(os.path.join(rel, k) if rel else k, depth + 1) for k in kids]
        if rel and any(found):
            groups.append(rel)
        elif rel:
            loose.append(rel)
        return any(found)

    visit("", 0)
    # A loose folder inside a loose folder is noise: keep only the topmost.
    loose = [p for p in loose if not any(p.startswith(q + "/") for q in loose)]
    return repos, groups, loose


def repo_state(root, rel):
    p = os.path.join(root, rel)
    url = git(p, "remote", "get-url", "origin")
    status = git(p, "status", "--porcelain") or ""
    unpushed = git(p, "log", "--branches", "--not", "--remotes", "--oneline") or ""
    stashes = git(p, "stash", "list") or ""
    others = []
    for name in (git(p, "remote") or "").split():
        if name != "origin":
            others.append({"name": name,
                           "remote": parse_remote(git(p, "remote", "get-url", name))})
    return {
        "path": rel,
        "remote": parse_remote(url),
        "other_remotes": others,
        "branch": git(p, "branch", "--show-current") or "(detached)",
        "dirty": len([l for l in status.splitlines() if l.strip()]),
        "unpushed": len(unpushed.splitlines()) if unpushed else 0,
        "stashes": len(stashes.splitlines()) if stashes else 0,
        "last_commit": (git(p, "log", "-1", "--format=%cI") or "")[:10] or None,
        "claude_dir": os.path.isdir(os.path.join(CLAUDE_PROJECTS, enc(p))),
    }


def loose_state(root, rel):
    p = os.path.join(root, rel)
    n, newest = 0, 0.0
    for d, dirs, files in os.walk(p):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
        for f in files:
            n += 1
            try:
                newest = max(newest, os.path.getmtime(os.path.join(d, f)))
            except OSError:
                pass
        if n > 5000:
            break
    return {"path": rel, "files": n,
            "newest": time.strftime("%Y-%m-%d", time.localtime(newest)) if newest else None}


def gh_repos():
    code, out, err = run("gh", "repo", "list", OWNER, "--limit", "1000", "--json",
                         "name,isArchived,isPrivate,isFork,pushedAt", timeout=120)
    if code:
        sys.exit(f"gh repo list failed - is gh installed and authenticated?\n{err}")
    return {r["name"]: r for r in json.loads(out)}


def canonical(remote, gh):
    """(canonical 'owner/name', status). GitHub's API follows renames, so a
    remote still pointing at an old name resolves to the new one."""
    if not remote:
        return None, "no-remote"
    if "/" not in remote or "://" in remote or "@" in remote:
        return None, "non-github"
    owner, name = remote.split("/", 1)
    if owner.lower() == OWNER.lower() and name in gh:
        return f"{OWNER}/{name}", "ok"
    code, out, err = run("gh", "api", f"repos/{remote}", "--jq", ".full_name")
    if code:
        return None, "gone" if "404" in err else "unchecked"
    return out, ("ok" if out.lower() == remote.lower() else "renamed")


def cmd_scan(args):
    code, _, err = run("git", "-C", DOTFILES, "pull", "--ff-only", "--quiet", timeout=60)
    pulled = code == 0
    root = os.path.expanduser(args.root)
    repo_paths, groups, loose_paths = walk(root)
    gh = gh_repos()
    with ThreadPoolExecutor(max_workers=8) as ex:
        repos = list(ex.map(lambda r: repo_state(root, r), repo_paths))
        resolved = list(ex.map(lambda r: canonical(r["remote"], gh), repos))
    for r, (canon, status) in zip(repos, resolved):
        r["canonical"], r["status"] = canon, status
        if canon and canon.split("/")[0].lower() == OWNER.lower():
            meta = gh.get(canon.split("/", 1)[1], {})
            r["archived"] = bool(meta.get("isArchived"))

    # Claude history folders for paths under the root that no longer exist.
    live = set()
    for d, dirs, _ in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
        live.add(enc(d))
        if d[len(root):].count(os.sep) >= MAX_DEPTH + 2:
            dirs[:] = []
    prefix = enc(root)
    orphans = sorted(n for n in (os.listdir(CLAUDE_PROJECTS) if os.path.isdir(CLAUDE_PROJECTS) else [])
                     if n.startswith(prefix + "-") and n not in live)

    manifest = {
        "machine": host_name(args),
        "root": args.root,
        "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "repos": sorted(repos, key=lambda r: r["path"].lower()),
        "groups": groups,
        "loose": [loose_state(root, p) for p in loose_paths],
        "orphan_claude_dirs": [n[len(prefix) + 1:] for n in orphans],
    }
    os.makedirs(STATE, exist_ok=True)
    path = os.path.join(STATE, f"{manifest['machine']}.json")
    with open(path, "w") as f:
        json.dump(manifest, f, indent=1)
        f.write("\n")
    # Cache the GitHub list for `report`; it isn't per-machine, so it stays
    # out of the repo.
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
                         "supervisor", "gh.json")
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w") as f:
        json.dump({"fetched": manifest["scanned_at"], "repos": gh}, f)
    print(json.dumps({"machine": manifest["machine"], "manifest": path,
                      "pulled_dotfiles": pulled, "pull_error": None if pulled else err,
                      "repos": len(repos), "groups": groups,
                      "loose": loose_paths, "orphan_claude_dirs": len(orphans)}, indent=1))


# ---------------------------------------------------------------- report

def load_manifests():
    out = {}
    for f in sorted(os.listdir(STATE)) if os.path.isdir(STATE) else []:
        if f.endswith(".json"):
            with open(os.path.join(STATE, f)) as fh:
                m = json.load(fh)
            out[m["machine"]] = m
    return out


def at_risk(r):
    bits = [f"{r[k]} {label}" for k, label in
            (("dirty", "uncommitted"), ("unpushed", "unpushed"), ("stashes", "stashed")) if r.get(k)]
    return ", ".join(bits)


def findings(manifests, gh):
    f = defaultdict(list)
    presence = defaultdict(dict)          # canonical -> machine -> [paths]
    for host, m in manifests.items():
        by_canon = defaultdict(list)
        for r in m["repos"]:
            key = r.get("canonical") or r.get("remote") or f"(no remote) {r['path']}"
            by_canon[key].append(r)
            presence[key].setdefault(host, []).append(r["path"])
            base = os.path.basename(r["path"])
            want = r["canonical"].split("/", 1)[1] if r.get("canonical") else None
            if r["status"] == "renamed":
                f["renamed_on_github"].append({"machine": host, "path": r["path"],
                                               "remote": r["remote"], "now": r["canonical"]})
            if want and base != want:
                parent = os.path.dirname(r["path"])
                f["name_mismatch"].append({
                    "machine": host, "path": r["path"], "repo": r["canonical"],
                    "suggest": os.path.join(parent, want) if parent else want,
                    "at_risk": at_risk(r)})
            if r["status"] in ("gone", "no-remote", "non-github", "unchecked"):
                f["no_github_repo"].append({"machine": host, "path": r["path"],
                                            "status": r["status"], "remote": r.get("remote"),
                                            "other_remotes": r.get("other_remotes", []),
                                            "at_risk": at_risk(r)})
            elif r.get("canonical") and r["canonical"].split("/")[0].lower() != OWNER.lower():
                f["other_owner"].append({"machine": host, "path": r["path"], "repo": r["canonical"]})
            if r.get("archived"):
                f["archived_but_cloned"].append({"machine": host, "path": r["path"],
                                                 "repo": r["canonical"]})
            if at_risk(r):
                f["at_risk"].append({"machine": host, "path": r["path"], "state": at_risk(r),
                                     "branch": r["branch"]})
        for key, rs in by_canon.items():
            if len(rs) > 1 and not key.startswith("(no remote)"):
                f["duplicate_clone"].append({"machine": host, "repo": key, "copies": [
                    {"path": r["path"], "last_commit": r["last_commit"],
                     "branch": r["branch"], "at_risk": at_risk(r)} for r in rs]})
        for l in m["loose"]:
            f["not_in_git"].append({"machine": host, **l})
        if m["orphan_claude_dirs"]:
            f["orphan_claude_dirs"].append({"machine": host, "names": m["orphan_claude_dirs"]})

    if len(manifests) > 1:
        for key, hosts in presence.items():
            paths = {p for ps in hosts.values() for p in ps}
            if len(paths) > 1 and len(hosts) > 1:
                f["path_differs"].append({"repo": key, "paths": hosts})
            missing = sorted(set(manifests) - set(hosts))
            if missing and not key.startswith("(no remote)"):
                f["missing_on"].append({"repo": key, "on": sorted(hosts), "missing": missing})
        roots = {h: m["root"] for h, m in manifests.items()}
        if len(set(roots.values())) > 1:
            f["root_differs"].append(roots)
    layouts = {h: sorted(m["groups"]) for h, m in manifests.items()}
    cloned = {k.split("/", 1)[1] for k in presence if k.startswith(OWNER + "/")}
    for m in manifests.values():           # a second remote counts as cloned too
        for r in m["repos"]:
            for o in r.get("other_remotes", []):
                if (o["remote"] or "").startswith(OWNER + "/"):
                    cloned.add(o["remote"].split("/", 1)[1])
    never = sorted(n for n, r in gh.items() if n not in cloned and not r.get("isArchived"))
    return dict(f), presence, layouts, never


def md_report(manifests, f, presence, layouts, never, host):
    L = [f"# Supervisor report — {time.strftime('%Y-%m-%d')}", "",
         f"Run on **{host}**. Machines with a manifest: " +
         ", ".join(f"**{h}** (scanned {m['scanned_at'][:10]}, root `{m['root']}`)"
                   for h, m in manifests.items()) + ".", "",
         "<!-- recommendations -->", ""]
    hosts = list(manifests)
    L += ["## What's on which machine", "",
          "| Repo | " + " | ".join(hosts) + " |", "|---|" + "---|" * len(hosts)]
    for key in sorted(presence, key=str.lower):
        cells = []
        for h in hosts:
            ps = presence[key].get(h, [])
            cells.append("<br>".join(f"`{p}`" for p in ps) if ps else "—")
        L.append(f"| {key} | " + " | ".join(cells) + " |")
    L += ["", "Group folders (folders that only hold repos): " +
          "; ".join(f"**{h}**: " + (", ".join(f"`{g}`" for g in gs) or "none (flat)")
                    for h, gs in layouts.items()), ""]

    def section(title, rows, fmt):
        if rows:
            L.extend([f"## {title}", ""] + [f"- {fmt(r)}" for r in rows] + [""])

    risk = lambda r: f" ⚠ {r['at_risk']}" if r.get("at_risk") else ""
    section("Folder name ≠ GitHub repo name", f.get("name_mismatch"),
            lambda r: f"**{r['machine']}** `{r['path']}` → `{r['suggest']}` ({r['repo']}){risk(r)}")
    section("Repo renamed on GitHub (origin URL is stale)", f.get("renamed_on_github"),
            lambda r: f"**{r['machine']}** `{r['path']}`: origin `{r['remote']}` is now `{r['now']}`")
    section("Duplicate clones on one machine", f.get("duplicate_clone"),
            lambda r: f"**{r['machine']}** {r['repo']}: " + "; ".join(
                f"`{c['path']}` ({c['branch']}, last commit {c['last_commit']}"
                + (f", ⚠ {c['at_risk']}" if c["at_risk"] else "") + ")" for c in r["copies"]))
    section("Same repo, different paths across machines", f.get("path_differs"),
            lambda r: f"{r['repo']}: " + "; ".join(f"**{h}** " + ", ".join(f"`{p}`" for p in ps)
                                                  for h, ps in r["paths"].items()))
    section("Projects root differs", f.get("root_differs"),
            lambda r: "; ".join(f"**{h}** `{p}`" for h, p in r.items()))
    section("No GitHub repo behind it", f.get("no_github_repo"),
            lambda r: f"**{r['machine']}** `{r['path']}`: origin {r['status']}"
                      + (f" ({r['remote']})" if r.get("remote") else "")
                      + "".join(f"; also remote `{o['name']}` → {o['remote']}"
                                for o in r.get("other_remotes", [])) + risk(r))
    section("Folders not under git", f.get("not_in_git"),
            lambda r: f"**{r['machine']}** `{r['path']}/` — " +
                      (f"{r['files']} files, newest {r['newest']}" if r["files"] else "empty"))
    section("Archived on GitHub but still cloned", f.get("archived_but_cloned"),
            lambda r: f"**{r['machine']}** `{r['path']}` ({r['repo']})")
    section("Clones of other people's repos", f.get("other_owner"),
            lambda r: f"**{r['machine']}** `{r['path']}` ({r['repo']})")
    section("Unsaved work (settle before moving or removing)", f.get("at_risk"),
            lambda r: f"**{r['machine']}** `{r['path']}` on {r['branch']}: {r['state']}")
    section("Present on some machines, missing on others", f.get("missing_on"),
            lambda r: f"{r['repo']}: on {', '.join(r['on'])}; missing on {', '.join(r['missing'])}")
    section("Claude history for folders that no longer exist", f.get("orphan_claude_dirs"),
            lambda r: f"**{r['machine']}**: " + ", ".join(f"`{n}`" for n in r["names"]))
    if never:
        L += ["## On GitHub, cloned on no machine", "",
              f"{len(never)} unarchived repos: " + ", ".join(never), ""]
    return "\n".join(L)


def cmd_report(args):
    manifests = load_manifests()
    if not manifests:
        sys.exit("no manifests yet - run `scan` first")
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
                         "supervisor", "gh.json")
    try:
        with open(cache) as fh:
            gh = json.load(fh)["repos"]
    except (OSError, ValueError, KeyError):
        gh = gh_repos()
    host = host_name(args)
    f, presence, layouts, never = findings(manifests, gh)
    out = os.path.expanduser(args.out or os.path.join(
        DOTFILES, "NOTES", f"supervisor-{time.strftime('%Y-%m-%d')}-{host}.md"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as fh:
        fh.write(md_report(manifests, f, presence, layouts, never, host) + "\n")
    stale = {h: m["scanned_at"][:10] for h, m in manifests.items()
             if m["scanned_at"][:10] < time.strftime("%Y-%m-%d", time.localtime(time.time() - 14 * 86400))}
    print(json.dumps({"report": out, "machines": list(manifests), "stale_manifests": stale,
                      "counts": {k: len(v) for k, v in f.items()},
                      "findings": f, "never_cloned": len(never)}, indent=1))


# ---------------------------------------------------------------- rename

def cmd_rename(args):
    root = os.path.realpath(os.path.expanduser(args.root))
    old = os.path.realpath(os.path.join(root, args.old))
    new = os.path.realpath(os.path.join(root, args.new))
    for p in (old, new):
        if not p.startswith(root + os.sep):
            sys.exit(f"refusing: {p} is outside {root}")
    if not os.path.isdir(old):
        sys.exit(f"no such folder: {old}")
    if os.path.exists(new):
        sys.exit(f"refusing: {new} already exists")
    cwd = os.path.realpath(os.getcwd())
    if cwd == old or cwd.startswith(old + os.sep):
        sys.exit("refusing: the current session is inside that folder; run from elsewhere")

    # Claude history/memory folders for the project and any subfolder of it.
    moves = []
    if os.path.isdir(CLAUDE_PROJECTS):
        names = set(os.listdir(CLAUDE_PROJECTS))
        for d, dirs, _ in os.walk(old):
            dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
            if enc(d) in names:
                moves.append((enc(d), enc(new + d[len(old):])))
    clash = [b for _, b in moves if os.path.exists(os.path.join(CLAUDE_PROJECTS, b))]
    if clash:
        sys.exit(f"refusing: Claude history already exists at {', '.join(clash)}")

    os.makedirs(os.path.dirname(new), exist_ok=True)
    os.rename(old, new)
    for a, b in moves:
        os.rename(os.path.join(CLAUDE_PROJECTS, a), os.path.join(CLAUDE_PROJECTS, b))
    remote = None
    if args.set_remote:
        remote = f"https://github.com/{args.set_remote}.git"
        git(new, "remote", "set-url", "origin", remote)
    # Remove group folders left empty by the move.
    parent = os.path.dirname(old)
    while parent != root and os.path.isdir(parent) and not os.listdir(parent):
        os.rmdir(parent)
        parent = os.path.dirname(parent)
    print(json.dumps({"moved": [old, new], "claude_dirs_moved": moves,
                      "origin": remote}, indent=1))


def cmd_adopt(args):
    """Reattach a Claude history folder left behind by an old path."""
    root = os.path.realpath(os.path.expanduser(args.root))
    src = os.path.join(CLAUDE_PROJECTS, enc(root) + "-" + args.orphan)
    target = os.path.realpath(os.path.join(root, args.path))
    dst = os.path.join(CLAUDE_PROJECTS, enc(target))
    if not os.path.isdir(src):
        sys.exit(f"no such history folder: {src}")
    if not os.path.isdir(target):
        sys.exit(f"no such project folder: {target}")
    if os.path.exists(dst):
        sys.exit(f"refusing: {target} already has Claude history at {dst}; merge by hand")
    os.rename(src, dst)
    print(json.dumps({"moved": [src, dst]}, indent=1))


# ---------------------------------------------------------------- publish

def cmd_publish(args):
    host = host_name(args)
    paths = [os.path.join("supervisor", f"{host}.json")]
    notes = os.path.join(DOTFILES, "NOTES")
    if os.path.isdir(notes):
        paths += [os.path.join("NOTES", n) for n in os.listdir(notes) if n.startswith("supervisor-")]
    run("git", "-C", DOTFILES, "add", "--", *paths)
    code, out, err = run("git", "-C", DOTFILES, "commit", "-m",
                         f"supervisor: {host} manifest {time.strftime('%Y-%m-%d')}",
                         "--", *paths)
    if code and "nothing" in (out + err):
        print("nothing changed; not committing")
        return
    if code:
        sys.exit(f"commit failed: {err or out}")
    for step in (("pull", "--rebase", "--autostash", "--quiet"), ("push", "--quiet")):
        code, out, err = run("git", "-C", DOTFILES, *step, timeout=120)
        if code:
            sys.exit(f"git {step[0]} failed: {err or out}")
    print(f"committed and pushed: {', '.join(paths)}")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    r = sub.add_parser("report"); r.add_argument("--out")
    rn = sub.add_parser("rename"); rn.add_argument("old"); rn.add_argument("new")
    rn.add_argument("--set-remote", metavar="OWNER/NAME")
    ad = sub.add_parser("adopt"); ad.add_argument("orphan"); ad.add_argument("path")
    pb = sub.add_parser("publish")
    for x in (s, r, rn, ad, pb):
        x.add_argument("--root", default=DEFAULT_ROOT)
        x.add_argument("--host")
    args = p.parse_args()
    {"scan": cmd_scan, "report": cmd_report, "rename": cmd_rename,
     "adopt": cmd_adopt, "publish": cmd_publish}[args.cmd](args)


if __name__ == "__main__":
    main()
