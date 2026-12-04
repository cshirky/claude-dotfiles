#!/usr/bin/env python3
"""Recreate a directory tree from a saved `ls` listing.

Works best with recursive output, which names every directory:

    ls -R  > listing.txt      # dirs come from the "path:" headers
    ls -lR > listing.txt      # also uses 'd' lines, so empty dirs are caught
    ls -F  > listing.txt      # non-recursive: dirs are the names ending in '/'
    ls -l  > listing.txt      # non-recursive: dirs are the lines starting 'd'

Plain `ls` (no -R, -l or -F) can't tell files from directories; pass
--all-dirs to treat every name as a directory.

Directories that already exist are skipped. Only directories are created,
never files. Paths are kept inside the destination folder.

Usage:
    python3 mkdirs_from_ls.py listing.txt [DEST] [--dry-run] [--all-dirs]
"""
import argparse
import re
import sys
from pathlib import Path, PurePosixPath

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


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("listing", help="text file holding the ls output ('-' for stdin)")
    ap.add_argument("dest", nargs="?", default=".", help="where to build the tree (default: .)")
    ap.add_argument("--dry-run", action="store_true", help="show what would be created")
    ap.add_argument("--all-dirs", action="store_true",
                    help="treat every name as a directory (for plain `ls` output)")
    args = ap.parse_args()

    if args.listing == "-":
        lines = sys.stdin.readlines()
    else:
        lines = Path(args.listing).read_text(errors="replace").splitlines()

    dest = Path(args.dest).resolve()
    created = skipped = refused = 0

    for rel in sorted(parse_listing(lines, args.all_dirs), key=lambda p: len(p.parts)):
        target = safe_target(dest, rel)
        if target is None:
            if rel.parts and rel != PurePosixPath("."):
                print(f"refused (outside dest): {rel}", file=sys.stderr)
                refused += 1
            continue
        if target.is_dir():
            skipped += 1
            continue
        if target.exists():
            print(f"refused (a file is in the way): {target}", file=sys.stderr)
            refused += 1
            continue
        print(f"{'would create' if args.dry_run else 'created'}: {target}")
        if not args.dry_run:
            target.mkdir(parents=True, exist_ok=True)
        created += 1

    print(f"\n{created} {'to create' if args.dry_run else 'created'}, "
          f"{skipped} already existed, {refused} refused")


if __name__ == "__main__":
    main()
