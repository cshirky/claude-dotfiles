#!/usr/bin/env python3
"""Recreate a project folder layout on another machine, and clone the repos.

Subcommands:

  list [--root DIR] > tree.txt
      Scan DIR (default ~/ai_projects) and print one path per line, relative
      to DIR. A git repo is printed as `path`; a plain group folder is printed
      as `path/` (trailing slash). Run this on the source machine.

  build FILE [--root DIR] [--owner cshirky] [--dry-run] [--ls] [--all-dirs]
             [--clone | --no-clone]
      Run on the target machine. FILE is either a tree.txt from `list`, or
      with --ls a saved `ls` listing:

          ls -R  > listing.txt      # dirs come from the "path:" headers
          ls -lR > listing.txt      # also uses 'd' lines, so empty dirs are caught
          ls -F  > listing.txt      # non-recursive: names ending in '/'
          ls -l  > listing.txt      # non-recursive: lines starting 'd'

      Plain `ls` can't tell files from directories; add --all-dirs to treat
      every name as a directory. Use `-` as FILE to read stdin.

      Folders are created with mkdir -p; existing ones are skipped; only
      folders are ever created, never files; paths stay inside --root.
      Repos are cloned from github.com/<owner>/<last-path-part>. A tree.txt
      clones by default. An --ls listing doesn't say which folders are repos,
      so it only clones (its leaf folders) when you add --clone. If no such
      GitHub repo exists the folder is left empty and reported.

Needs python3, plus git and an authenticated `gh` for cloning.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", ".cache"}
MAX_DEPTH = 3


# ---------- list ----------

def cmd_list(args):
    root = os.path.expanduser(args.root)

    def visit(rel, depth):
        path = os.path.join(root, rel) if rel else root
        if rel and os.path.isdir(os.path.join(path, ".git")):
            print(rel)
            return
        try:
            names = sorted(n for n in os.listdir(path)
                           if n not in SKIP and os.path.isdir(os.path.join(path, n)))
        except OSError:
            return
        if rel:
            print(rel + "/")
        if depth < MAX_DEPTH:
            for n in names:
                visit(os.path.join(rel, n) if rel else n, depth + 1)

    visit("", 0)


# ---------- reading an input file into [(PurePosixPath, is_repo)] ----------

# `ls -l` line: perms, links, owner, group, size, 3 date fields, name
LONG_RE = re.compile(
    r"^([dlcbps-])[rwxsStTl.+-]{9}[.+@]?\s+\d+\s+\S+\s+\S+\s+[\d,\s]+?\s+"
    r"\S+\s+\S+\s+\S+\s(.+)$"
)


def unquote(name: str) -> str:
    """Undo GNU ls's 'quoting' of names with spaces or odd characters."""
    if len(name) >= 2 and name[0] == name[-1] and name[0] in "'\"":
        return name[1:-1]
    return name


def parse_listing(lines, all_dirs=False):
    """Return a set of relative directory paths (PurePosixPath)."""
    dirs = set()
    root = None          # first "path:" header; later headers are relative to it
    current = PurePosixPath(".")

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip() or line.startswith("total "):
            continue

        # Section header from ls -R, e.g. "./src/lib:"
        if line.endswith(":") and not LONG_RE.match(line):
            header = PurePosixPath(unquote(line[:-1]))
            if root is None:
                root = header
            try:
                current = header.relative_to(root)
            except ValueError:
                current = header  # unrelated root; keep as-is (sanitised later)
            dirs.add(current)
            continue

        m = LONG_RE.match(line)
        if m:
            kind, name = m.groups()
            if kind != "d":
                continue
            name = unquote(name)
        else:
            # Short format; may hold several names per line if ls wrote columns
            names = line.split() if "  " in line else [line.strip()]
            for n in names:
                n = unquote(n)
                if n.endswith("/"):
                    dirs.add(current / n.rstrip("/"))
                elif all_dirs and n not in (".", ".."):
                    dirs.add(current / n.rstrip("*@=|"))
            continue

        if name not in (".", ".."):
            dirs.add(current / name)

    return dirs


def safe_target(dest: Path, rel: PurePosixPath):
    """Map rel under dest, refusing anything that escapes it."""
    parts = [p for p in rel.parts if p not in ("", ".", "/")]
    if not parts or ".." in parts:
        return None
    target = (dest / Path(*parts)).resolve()
    try:
        target.relative_to(dest)
    except ValueError:
        return None
    return target


def read_tree(lines):
    """tree.txt -> [(rel path, is_repo)]; trailing slash means group folder."""
    out = []
    for line in lines:
        line = line.strip()
        if line and not line.startswith("#"):
            out.append((PurePosixPath(line.rstrip("/")), not line.endswith("/")))
    return out


def read_ls(lines, all_dirs):
    """ls listing -> [(rel path, is_leaf)]; leaves are the clone candidates."""
    dirs = parse_listing(lines, all_dirs)
    parents = {p for d in dirs for p in d.parents}
    return [(d, d not in parents) for d in sorted(dirs, key=lambda p: len(p.parts))]


# ---------- build ----------

def has_git(path):
    return (path / ".git").is_dir()


def cmd_build(args):
    if args.file == "-":
        lines = sys.stdin.read().splitlines()
    else:
        lines = Path(args.file).read_text(errors="replace").splitlines()
    entries = read_ls(lines, args.all_dirs) if args.ls else read_tree(lines)
    clone = args.clone if args.clone is not None else not args.ls

    dest = Path(os.path.expanduser(args.root)).resolve()
    made = cloned = have = refused = 0
    no_repo = []

    for rel, is_repo in entries:
        target = safe_target(dest, rel)
        if target is None:
            if rel.parts and rel != PurePosixPath("."):
                print(f"refused (outside root): {rel}", file=sys.stderr)
                refused += 1
            continue
        if target.exists() and not target.is_dir():
            print(f"refused (a file is in the way): {target}", file=sys.stderr)
            refused += 1
            continue

        if not (clone and is_repo):
            if target.is_dir():
                have += 1
            else:
                print(f"{'would create' if args.dry_run else 'created'}  {rel}/")
                if not args.dry_run:
                    target.mkdir(parents=True, exist_ok=True)
                made += 1
            continue

        if has_git(target):
            print(f"have     {rel}")
            have += 1
            continue
        if target.is_dir() and any(target.iterdir()):
            print(f"refused (exists, not empty, not a repo): {rel}", file=sys.stderr)
            refused += 1
            continue
        repo = f"{args.owner}/{rel.name}"
        if args.dry_run:
            print(f"would clone  {repo} -> {rel}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["gh", "repo", "clone", repo, str(target)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            print(f"cloned   {repo} -> {rel}")
            cloned += 1
        else:
            target.mkdir(parents=True, exist_ok=True)
            err = r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "clone failed"
            print(f"empty    {rel}  (no repo {repo}: {err})")
            no_repo.append(str(rel))
            made += 1

    verb = "to create" if args.dry_run else "created"
    print(f"\n{made} folders {verb}, {cloned} repos cloned, "
          f"{have} already there, {refused} refused")
    if no_repo:
        print("No matching GitHub repo for: " + ", ".join(no_repo))


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--root", default="~/ai_projects")
    b = sub.add_parser("build")
    b.add_argument("file", help="tree.txt from `list`, or an ls listing with --ls ('-' = stdin)")
    b.add_argument("--root", default="~/ai_projects", help="where to build (default: ~/ai_projects)")
    b.add_argument("--owner", default="cshirky")
    b.add_argument("--dry-run", action="store_true")
    b.add_argument("--ls", action="store_true", help="FILE is saved `ls` output")
    b.add_argument("--all-dirs", action="store_true",
                   help="with --ls: treat every name as a directory (plain `ls`)")
    b.add_argument("--clone", action=argparse.BooleanOptionalAction, default=None,
                   help="clone repos (default: on for tree.txt, off for --ls)")
    args = p.parse_args()
    {"list": cmd_list, "build": cmd_build}[args.cmd](args)


if __name__ == "__main__":
    main()
