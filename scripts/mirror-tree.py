#!/usr/bin/env python3
"""Recreate a project folder layout from a text file, cloning the repos.

Two subcommands:

  list  [--root DIR] > tree.txt
      Scan DIR (default ~/ai_projects) and print one path per line, relative
      to DIR. A git repo is printed as `path`; a plain group folder holding
      repos is printed as `path/` (trailing slash). Run this on the source
      machine.

  build tree.txt [--root DIR] [--owner cshirky] [--dry-run]
      Read that file on the other machine. Lines ending in `/` are created
      with mkdir -p. Other lines are cloned from github.com/<owner>/<name>,
      where <name> is the last path component, into that path. If no such
      repo exists the folder is created empty and reported. Existing repos
      are skipped. Blank lines and lines starting with # are ignored.

Needs `gh` (authenticated) and git for `build`.
"""
import argparse
import os
import subprocess
import sys

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", ".cache"}
MAX_DEPTH = 3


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


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def cmd_build(args):
    root = os.path.expanduser(args.root)
    made = cloned = skipped = 0
    missing = []
    with open(args.file) as f:
        lines = [l.strip() for l in f]
    for line in lines:
        if not line or line.startswith("#"):
            continue
        is_group = line.endswith("/")
        rel = line.rstrip("/")
        if os.path.isabs(rel) or ".." in rel.split("/"):
            print(f"skip (unsafe path): {line}", file=sys.stderr)
            continue
        dest = os.path.join(root, rel)

        if is_group:
            if args.dry_run:
                print(f"mkdir  {rel}/")
            else:
                os.makedirs(dest, exist_ok=True)
            made += 1
            continue

        if os.path.isdir(os.path.join(dest, ".git")):
            print(f"have   {rel}")
            skipped += 1
            continue

        repo = f"{args.owner}/{os.path.basename(rel)}"
        if args.dry_run:
            print(f"clone  {repo} -> {rel}")
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.isdir(dest) and os.listdir(dest):
            print(f"skip   {rel} (exists, not empty, not a repo)", file=sys.stderr)
            skipped += 1
            continue
        r = run("gh", "repo", "clone", repo, dest)
        if r.returncode == 0:
            print(f"cloned {repo} -> {rel}")
            cloned += 1
        else:
            os.makedirs(dest, exist_ok=True)
            print(f"empty  {rel} (no repo {repo}: {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else 'clone failed'})")
            missing.append(rel)
            made += 1

    print(f"\n{made} folders made, {cloned} repos cloned, {skipped} skipped")
    if missing:
        print("No matching GitHub repo for: " + ", ".join(missing))


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--root", default="~/ai_projects")
    b = sub.add_parser("build")
    b.add_argument("file")
    b.add_argument("--root", default="~/ai_projects")
    b.add_argument("--owner", default="cshirky")
    b.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    {"list": cmd_list, "build": cmd_build}[args.cmd](args)


if __name__ == "__main__":
    main()
