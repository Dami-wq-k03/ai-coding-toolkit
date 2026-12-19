#!/usr/bin/env python3
"""Reconstruct a scoped directory snapshot from explicit byte-level operations."""

import argparse
import json
import os
from pathlib import Path
import stat
import sys


SNAPSHOT_LIMIT = 64 * 1024 * 1024
RECIPE_LIMIT = 1024 * 1024


class Unsupported(ValueError):
    """The inputs or recipe cannot be compared unambiguously."""


def relative_path(value):
    if (
        not isinstance(value, str)
        or any(part in {"", ".", "..", ".git"} for part in value.split("/"))
        or any(ch in "\\:" or ord(ch) < 32 or ord(ch) == 127 for ch in value)
    ):
        raise Unsupported(f"invalid relative path: {value!r}")
    return value


def read_file(path, limit):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise Unsupported(f"not a regular file: {str(path)!r}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Unsupported(f"size limit exceeded at {str(path)!r}")
    return data


def raise_walk_error(error):
    raise error


def snapshot(root):
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise Unsupported(f"not a directory snapshot: {str(root)!r}")
    files = {}
    remaining = SNAPSHOT_LIMIT
    for parent, dirs, names in os.walk(root, onerror=raise_walk_error):
        for name in sorted(dirs):
            path = Path(parent) / name
            relative_path(path.relative_to(root).as_posix())
            if not stat.S_ISDIR(path.lstat().st_mode):
                raise Unsupported(f"not an ordinary directory: {str(path)!r}")
        for name in sorted(names):
            path = Path(parent) / name
            key = relative_path(path.relative_to(root).as_posix())
            files[key] = read_file(path, remaining)
            remaining -= len(files[key])
    return files


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Unsupported(f"duplicate recipe key: {key!r}")
        result[key] = value
    return result


def load_recipe(path):
    data = json.loads(read_file(path, RECIPE_LIMIT).decode("utf-8"), object_pairs_hook=no_duplicate_keys)
    if (
        not isinstance(data, dict) or set(data) != {"version", "operations"}
        or type(data["version"]) is not int or data["version"] != 1
        or not isinstance(data["operations"], list) or not data["operations"]
    ):
        raise Unsupported("expected version 1 and a non-empty operations list")
    return data["operations"]


def exact_fields(op, required, optional=()):
    if not set(required) <= op.keys() <= (set(required) | set(optional)):
        raise Unsupported(f"unexpected fields for {op['op']!r}")


def as_bytes(value, field, single_line=False):
    if not isinstance(value, str) or not value or (single_line and ("\n" in value or "\r" in value)):
        raise Unsupported(f"expected non-empty {'single-line ' if single_line else ''}text in {field!r}")
    return value.encode("utf-8")


def unique_offset(content, text, field):
    offset = content.find(text)
    if offset < 0 or content.find(text, offset + 1) >= 0:
        raise Unsupported(f"{field} must occur exactly once")
    return offset


def put_file(files, path, content):
    if path not in files and any(name.startswith(path + "/") or path.startswith(name + "/") for name in files):
        raise Unsupported(f"file/directory collision at {path!r}")
    files[path] = content


def apply(files, op):
    kind = op.get("op") if isinstance(op, dict) else None
    if kind == "move-file":
        exact_fields(op, {"op", "from", "to"})
        source, target = relative_path(op["from"]), relative_path(op["to"])
        if source not in files or target in files:
            raise Unsupported(f"move-file needs an existing source and a new target: {source!r} → {target!r}")
        put_file(files, target, files.pop(source))
    elif kind == "move-block":
        exact_fields(op, {"op", "from", "to", "text"}, {"before"})
        source, target = relative_path(op["from"]), relative_path(op["to"])
        if source not in files or source == target:
            raise Unsupported(f"move-block needs an existing source and a different target: {source!r} → {target!r}")
        block = as_bytes(op["text"], "text")
        previous, following = files[source], files.get(target, b"")
        start = unique_offset(previous, block, f"text in {source!r}")
        insertion = (
            unique_offset(following, as_bytes(op["before"], "before"), f"anchor in {target!r}")
            if "before" in op else len(following)
        )
        put_file(files, target, following[:insertion] + block + following[insertion:])
        files[source] = previous[:start] + previous[start + len(block):]
    elif kind == "replace-reference":
        exact_fields(op, {"op", "path", "old", "new"})
        path = relative_path(op["path"])
        old, new = (as_bytes(op[field], field, single_line=True) for field in ("old", "new"))
        if path not in files or old == new:
            raise Unsupported("replacement needs an existing file and distinct text")
        content = files[path]
        offset = unique_offset(content, old, f"old text in {path!r}")
        files[path] = content[:offset] + new + content[offset + len(old):]
    else:
        raise Unsupported(f"unknown operation: {kind!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--recipe", type=Path, required=True)
    args = parser.parse_args()
    try:
        operations = load_recipe(args.recipe)
        reconstructed, target = snapshot(args.base), snapshot(args.target)
        for number, operation in enumerate(operations, 1):
            try:
                apply(reconstructed, operation)
            except (Unsupported, UnicodeError) as error:
                raise Unsupported(f"operation {number}: {error}") from error
    except (ValueError, OSError, RecursionError) as error:
        print(f"UNSUPPORTED: {error}", file=sys.stderr)
        return 2

    missing = reconstructed.keys() - target.keys()
    extra = target.keys() - reconstructed.keys()
    changed = {name for name in reconstructed.keys() & target.keys() if reconstructed[name] != target[name]}
    if missing or extra or changed:
        print("RESIDUAL: reconstructed snapshot differs from target")
        for label, names in (("missing from target", missing), ("extra in target", extra), ("content differs", changed)):
            for name in sorted(names):
                print(f"  {label}: {name!r}")
        return 1
    print(f"PASS: {len(operations)} operations reproduced {len(target)} files in scope")
    return 0


if __name__ == "__main__":
    sys.exit(main())
