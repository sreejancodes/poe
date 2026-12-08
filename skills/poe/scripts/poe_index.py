#!/usr/bin/env python3
"""Mechanics for poe index mode: list a project, propose areas, write blocks.

Usage:
  python3 poe_index.py scan <root> [--max-files 20] [--max-lines 3000] [--exclude P]...
  python3 poe_index.py trace <root> [--exclude P]...
  python3 poe_index.py changed <root> --areas A [A ...] [--exclude P]...
  python3 poe_index.py write <dir> <content-file> [--commit <sha>]

Every subcommand prints JSON to stdout (indent 2, sorted lists, paths relative
to the root with `/`). On an error it prints {"error": "..."} to stderr, exits
1 and leaves files untouched.

scan lists the project's files with sizes and line counts, proposes areas
(directories too big to read whole) and flags a greenfield project. write puts
a marker block into the dir's index file:

  <!-- poe:index start hash=<12 hex> -->
  <content>
  <!-- poe:index end -->

creating the file, appending the block, or replacing only the existing block;
text outside the block is never changed. The index file of a dir is the one of
CLAUDE.md / AGENTS.md that holds the poe block, else an existing CLAUDE.md,
else an existing AGENTS.md, else a new AGENTS.md; write reports its path. The hash is the first 12 hex digits
of the sha256 of the text between the marker lines, the commit line excluded.
`--commit` takes any commit-ish (HEAD, a short sha) and stores its full sha,
resolved by git in the file's directory. A `--commit` write whose content
equals the block's current content (commit lines ignored) only swaps the
commit line and keeps the stored hash, so a hand-edited block stays flagged as
edited; the reported hash is always the one stored in the start marker.

trace maps each output file (figure, table, data) to the notebook heading or
script line whose save call (savefig, to_csv, ggsave, ...) names it with a
string literal; non-literal paths are listed as unresolved calls and data or
image files no literal names are listed with writer "untraced". changed
reports, for the root and each given area, whether files changed since the
commit recorded in the root block and whether its block was hand-edited
(stored hash missing or not matching); CLAUDE.md / AGENTS.md files holding
poe blocks that are not the index file of the root or an area are listed as
orphan blocks.

Files are listed with `git ls-files` (tracked plus untracked-not-ignored) in a
git work tree, else by walking the directory. Both drop the IGNORED_DIRS below
and every `--exclude` path (an absolute one is taken relative to the root);
excluded paths are never opened. A root that git ignores is walked.
Python 3.9 standard library only.
"""

import argparse
import hashlib
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Directory names dropped at any depth.
IGNORED_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "build", "dist", "__pycache__",
    ".ipynb_checkpoints", ".pytest_cache", ".mypy_cache", ".tox",
}
# Directory names dropped only directly under the root (poe's own task dir;
# `skills/poe/` and the like are real code).
IGNORED_TOP_DIRS = {"poe"}

# Files counted by size only, never by lines.
DATA_EXTENSIONS = {
    ".csv", ".tsv", ".parquet", ".h5ad", ".h5", ".rds", ".npy", ".npz", ".pkl", ".xlsx",
    ".png", ".jpg", ".jpeg", ".svg", ".pdf", ".gif", ".tif", ".tiff",
}
MAX_LINE_COUNT_BYTES = 1024 * 1024
BINARY_SNIFF_BYTES = 8192

# Basenames that do not count when deciding whether a project is greenfield.
GREENFIELD_IGNORED_PREFIXES = ("README", "LICENSE", "CHANGELOG")
GREENFIELD_IGNORED_NAMES = {"CLAUDE.md", "AGENTS.md", ".gitignore", ".gitattributes"}
GREENFIELD_MAX_FILES = 3

START_MARKER_RE = re.compile(r"^\s*<!-- poe:index start(?: hash=(\S+))?\s*-->\s*$")
END_MARKER_RE = re.compile(r"^\s*<!-- poe:index end\s*-->\s*$")
COMMIT_LINE = "<!-- poe:index commit={sha} -->\n"
COMMIT_LINE_RE = re.compile(r"^\s*<!-- poe:index commit=(\S+)\s*-->\s*$")
END_MARKER = "<!-- poe:index end -->"

# Instruction file names that can hold a poe block, in order of preference
# when a dir has both and neither (or both) holds a block.
INDEX_FILE_NAMES = ("CLAUDE.md", "AGENTS.md")
NEW_INDEX_FILE_NAME = "AGENTS.md"  # created where a dir has neither


class PoeIndexError(Exception):
    """An error reported to the user as {"error": "..."}."""


# ---------------------------------------------------------------------------
# Listing and ignore rules (shared by all subcommands)


def run_git(root: Path, args: List[str]) -> Optional[str]:
    """Run git in root and return its stdout, or None when git fails or is missing."""
    try:
        result = subprocess.run(["git"] + args, cwd=root, capture_output=True, text=True)
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def is_git_work_tree(root: Path) -> bool:
    """Whether root is in a git work tree and not itself ignored by git (an
    ignored root has no tracked files, so it is walked instead)."""
    output = run_git(root, ["rev-parse", "--is-inside-work-tree"])
    if output is None or output.strip() != "true":
        return False
    return run_git(root, ["check-ignore", "-q", "."]) is None


def git_head(root: Path) -> Optional[str]:
    output = run_git(root, ["rev-parse", "--verify", "--quiet", "HEAD"])
    if output is None or not output.strip():
        return None
    return output.strip()


def normalise_exclude(path: str) -> str:
    """An --exclude argument as a clean root-relative posix path."""
    cleaned = posixpath.normpath(path.replace("\\", "/"))
    return cleaned.strip("/")


def root_excludes(root_arg: str, root: Path, paths: List[str]) -> List[str]:
    """--exclude arguments as root-relative paths. An absolute path is made
    relative to the root (as given or resolved); one outside the root is
    dropped, since nothing listed under the root can match it."""
    root_spellings = {posixpath.normpath(Path(root_arg).absolute().as_posix()), root.as_posix()}
    excludes = []
    for path in paths:
        cleaned = posixpath.normpath(path.replace("\\", "/"))
        if posixpath.isabs(cleaned):
            relative = None
            for spelling in root_spellings:
                if cleaned.startswith(spelling.rstrip("/") + "/"):
                    relative = posixpath.relpath(cleaned, spelling)
            if relative is None:
                continue
            cleaned = relative
        excludes.append(normalise_exclude(cleaned))
    return excludes


def is_excluded(rel_path: str, excludes: List[str]) -> bool:
    for exclude in excludes:
        if exclude in ("", "."):
            continue
        if rel_path == exclude or rel_path.startswith(exclude + "/"):
            return True
    return False


def is_ignored_dir(name: str, depth: int) -> bool:
    """Whether a directory with this name, `depth` levels below the root, is dropped."""
    if name in IGNORED_DIRS or name.endswith(".egg-info"):
        return True
    return depth == 0 and name in IGNORED_TOP_DIRS


def is_ignored(rel_path: str, excludes: List[str]) -> bool:
    """Whether a root-relative file path is dropped by the ignore rules or --exclude."""
    directories = rel_path.split("/")[:-1]
    for depth, name in enumerate(directories):
        if is_ignored_dir(name, depth):
            return True
    return is_excluded(rel_path, excludes)


def list_git_files(root: Path, excludes: List[str]) -> List[str]:
    tracked = run_git(root, ["-c", "core.quotepath=off", "ls-files", "-z"]) or ""
    untracked = run_git(root, ["-c", "core.quotepath=off", "ls-files", "-z", "--others", "--exclude-standard"]) or ""
    paths = set()
    for path in (tracked + untracked).split("\0"):
        if not path or is_ignored(path, excludes):
            continue  # ignored paths are never stat'ed
        # Tracked files deleted from disk, submodule dirs, dangling symlinks and
        # paths that cannot be stat'ed are not listed.
        if os.path.isfile(root / path):
            paths.add(path)
    return sorted(paths)


def list_walked_files(root: Path, excludes: List[str]) -> List[str]:
    paths = []
    for directory, dir_names, file_names in os.walk(root):
        rel_dir = Path(directory).relative_to(root).as_posix()
        rel_dir = "" if rel_dir == "." else rel_dir
        depth = 0 if not rel_dir else rel_dir.count("/") + 1
        kept_dirs = []
        for name in dir_names:
            rel_path = posixpath.join(rel_dir, name)
            if not is_ignored_dir(name, depth) and not is_excluded(rel_path, excludes):
                kept_dirs.append(name)
        dir_names[:] = kept_dirs  # os.walk does not descend into dropped dirs
        for name in file_names:
            if os.path.isfile(os.path.join(directory, name)):  # skips dangling symlinks, sockets, ...
                paths.append(posixpath.join(rel_dir, name))
    return sorted(paths)


def list_files(root: Path, excludes: List[str]) -> Tuple[bool, List[str]]:
    """(is git, sorted root-relative file paths after the ignore rules)."""
    in_git = is_git_work_tree(root)
    if in_git:
        return True, list_git_files(root, excludes)
    walked = list_walked_files(root, excludes)
    return False, [path for path in walked if not is_ignored(path, excludes)]


# ---------------------------------------------------------------------------
# scan


def count_lines(path: Path, size: int) -> Optional[int]:
    """Line count of a text file, or None for data files, big files and binaries."""
    if path.suffix.lower() in DATA_EXTENSIONS or size > MAX_LINE_COUNT_BYTES:
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None  # unreadable
    if b"\0" in data[:BINARY_SNIFF_BYTES]:
        return None
    lines = data.count(b"\n")
    if data and not data.endswith(b"\n"):
        lines += 1
    return lines


def describe_files(root: Path, paths: List[str]) -> List[Dict]:
    files = []
    for path in paths:
        full_path = root / path
        try:
            size = full_path.stat().st_size
        except OSError:
            continue  # vanished or unreadable since listing
        files.append({"path": path, "bytes": size, "lines": count_lines(full_path, size)})
    return files


def propose_areas(files: List[Dict], max_files: int, max_lines: int) -> List[Dict]:
    """Every directory (not the root) whose recursive totals exceed a threshold."""
    file_totals = {}  # type: Dict[str, int]
    line_totals = {}  # type: Dict[str, int]
    for entry in files:
        parts = entry["path"].split("/")[:-1]
        for end in range(1, len(parts) + 1):
            directory = "/".join(parts[:end])
            file_totals[directory] = file_totals.get(directory, 0) + 1
            line_totals[directory] = line_totals.get(directory, 0) + (entry["lines"] or 0)

    area_paths = sorted(
        directory for directory in file_totals
        if file_totals[directory] > max_files or line_totals[directory] > max_lines
    )
    areas = []
    for directory in area_paths:
        areas.append({
            "path": directory,
            "parent": nearest_area_ancestor(directory, area_paths),
            "files": file_totals[directory],
            "lines": line_totals[directory],
        })
    return areas


def nearest_area_ancestor(directory: str, area_paths: List[str]) -> str:
    parts = directory.split("/")
    for end in range(len(parts) - 1, 0, -1):
        ancestor = "/".join(parts[:end])
        if ancestor in area_paths:
            return ancestor
    return ""


def is_greenfield(paths: List[str]) -> bool:
    remaining = 0
    for path in paths:
        name = posixpath.basename(path)
        if name in GREENFIELD_IGNORED_NAMES or name.startswith(GREENFIELD_IGNORED_PREFIXES):
            continue
        remaining += 1
    return remaining <= GREENFIELD_MAX_FILES


def scan(root: Path, max_files: int, max_lines: int, excludes: List[str]) -> Dict:
    in_git, paths = list_files(root, excludes)
    files = describe_files(root, paths)
    return {
        "root": str(root),
        "git": in_git,
        "head": git_head(root) if in_git else None,
        "greenfield": is_greenfield(paths),
        "files": files,
        "areas": propose_areas(files, max_files, max_lines),
    }


# ---------------------------------------------------------------------------
# Marker blocks and write


def without_commit_lines(inner_text: str) -> str:
    """Block content with every `<!-- poe:index commit=... -->` line removed."""
    kept = [line for line in inner_text.splitlines(True) if not COMMIT_LINE_RE.match(line)]
    return "".join(kept)


def block_hash(inner_text: str) -> str:
    """First 12 hex of the sha256 of the block content, commit line excluded."""
    content = without_commit_lines(inner_text)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]


def find_block(text: str) -> Optional[Dict]:
    """Locate the poe block in an index file text.

    Returns None when there are no markers, else a dict with `start` (offset of
    the start marker line), `inner_start` (offset just after the start marker
    line), `end` (offset just after the end marker text, before its line break),
    `hash` (stored hash or None) and `inner` (text between the start marker
    line's newline and the end marker line). Raises PoeIndexError for broken
    markers.
    """
    starts = []  # (line start offset, inner start offset, stored hash)
    ends = []  # (line start offset, end of marker text)
    offset = 0
    for line in text.split("\n"):
        content = line[:-1] if line.endswith("\r") else line
        start_match = START_MARKER_RE.match(content)
        if start_match:
            starts.append((offset, offset + len(line) + 1, start_match.group(1)))
        elif END_MARKER_RE.match(content):
            ends.append((offset, offset + len(content)))
        offset += len(line) + 1

    if not starts and not ends:
        return None
    if len(starts) > 1:
        raise PoeIndexError("more than one poe:index start marker")
    if len(ends) > 1:
        raise PoeIndexError("more than one poe:index end marker")
    if not ends:
        raise PoeIndexError("poe:index start marker without end marker")
    if not starts:
        raise PoeIndexError("poe:index end marker without start marker")
    start_line, inner_start, stored_hash = starts[0]
    end_line, end_text = ends[0]
    if end_line < start_line:
        raise PoeIndexError("poe:index end marker before start marker")
    return {
        "start": start_line, "inner_start": inner_start, "end": end_text,
        "hash": stored_hash, "inner": text[inner_start:end_line],
    }


def holds_block(path: Path) -> bool:
    """Whether a file holds poe markers (broken markers count, so write and
    changed report the error on that file)."""
    try:
        return find_block(read_text(path)) is not None
    except PoeIndexError:
        return True


def index_file_name(directory: Path) -> str:
    """Name of the dir's index file: the file holding the poe block, else an
    existing CLAUDE.md, else an existing AGENTS.md, else AGENTS.md (new)."""
    existing = [name for name in INDEX_FILE_NAMES if (directory / name).is_file()]
    for name in existing:
        if holds_block(directory / name):
            return name
    if existing:
        return existing[0]
    return NEW_INDEX_FILE_NAME


def build_inner(content: str, commit: Optional[str]) -> str:
    """Normalised block content, with the commit line first when given."""
    inner = content.rstrip("\r\n") + "\n"
    if commit:
        inner = COMMIT_LINE.format(sha=commit) + inner
    for line in inner.split("\n"):
        if START_MARKER_RE.match(line) or END_MARKER_RE.match(line):
            raise PoeIndexError("content contains poe:index markers")
    return inner


def build_block(inner: str) -> str:
    """Block text (without a trailing newline) for normalised content."""
    return f"<!-- poe:index start hash={block_hash(inner)} -->\n{inner}{END_MARKER}"


def read_text(path: Path) -> str:
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def write_text(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def resolve_commit(directory: Path, revision: str) -> str:
    """The full sha of a commit-ish, resolved by git in directory."""
    output = run_git(directory, ["rev-parse", "--verify", "--quiet", revision + "^{commit}"])
    if output is None or not output.strip():
        raise PoeIndexError(f"not a commit in this git repository: {revision}")
    return output.strip()


def write_block(directory: Path, content_path: Path, commit: Optional[str]) -> Dict:
    if not content_path.is_file():
        raise PoeIndexError(f"content file not found: {content_path}")
    if not directory.is_dir():
        raise PoeIndexError(f"not a directory: {directory}")
    file_path = directory / index_file_name(directory)
    if commit:
        commit = resolve_commit(directory, commit)
    inner = build_inner(read_text(content_path), commit)
    block = build_block(inner)
    result = {"file": file_path.as_posix(), "action": "", "hash": block_hash(inner)}

    if not file_path.exists():
        write_text(file_path, block + "\n")
        result["action"] = "created"
        return result

    text = read_text(file_path)
    try:
        existing = find_block(text)
    except PoeIndexError as error:
        raise PoeIndexError(f"{file_path.as_posix()}: {error}")
    if existing is None:
        if text == "" or text.endswith("\n\n"):
            separator = ""
        elif text.endswith("\n"):
            separator = "\n"
        else:
            separator = "\n\n"
        write_text(file_path, text + separator + block + "\n")
        result["action"] = "appended"
        return result

    if commit and without_commit_lines(existing["inner"]) == without_commit_lines(inner):
        # Only the commit moves: keep the start marker line (and its stored
        # hash, or its lack of one) so an edited block stays edited.
        inner_end = existing["inner_start"] + len(existing["inner"])
        new_text = text[:existing["inner_start"]] + inner + text[inner_end:]
        result["hash"] = existing["hash"]  # the hash actually stored, None when absent
    else:
        new_text = text[:existing["start"]] + block + text[existing["end"]:]
    if new_text == text:
        result["action"] = "unchanged"
        return result
    write_text(file_path, new_text)
    result["action"] = "replaced"
    return result


# ---------------------------------------------------------------------------
# trace

# Save calls whose path argument is traced; group 1 is the reported call name.
SAVE_CALL_RE = re.compile(
    r"\b(np\.savez|np\.save|pickle\.dump|write\.csv|savefig|to_csv|to_parquet|to_excel"
    r"|to_pickle|write_h5ad|ggsave|write_csv|saveRDS)\s*\("
)
# Keyword arguments that may hold the output path.
PATH_KEYWORDS = {"file", "filename", "fname", "path", "path_or_buf", "filepath", "excel_writer"}
# Calls whose path is the 2nd positional argument: write.csv(x, file),
# write_csv(x, file), saveRDS(object, file), pickle.dump(obj, open(path)).
# Every other call (and open) takes the path first.
SECOND_POSITIONAL_PATH_CALLS = {"write.csv", "write_csv", "saveRDS", "pickle.dump"}
KEYWORD_ARG_RE = re.compile(r"^([A-Za-z_.][\w.]*)\s*=(?!=)\s*(.*)$", re.DOTALL)
STRING_LITERAL_RE = re.compile(r"""^([rRbBuUfF]{0,2})('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")$""", re.DOTALL)
OPEN_CALL_RE = re.compile(r"^open\s*\(", re.DOTALL)
MARKDOWN_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
SCRIPT_EXTENSIONS = {".py", ".r"}
MAX_CALL_CHARS = 2000


def call_arguments(text: str, open_paren: int) -> Optional[List[str]]:
    """Top-level arguments of the call whose `(` is at open_paren, or None if
    unclosed. `#` comments (outside string literals) are left out."""
    arguments = []
    current = []  # characters of the argument being read
    depth = 0
    quote = ""
    end = min(len(text), open_paren + MAX_CALL_CHARS)
    index = open_paren + 1
    while index < end:
        char = text[index]
        if quote:
            current.append(char)
            if char == "\\" and index + 1 < end:
                index += 1
                current.append(text[index])
            elif char == quote:
                quote = ""
        elif char == "#":
            newline = text.find("\n", index, end)
            index = end if newline == -1 else newline  # skip to the end of the line
            continue
        elif char in "'\"":
            quote = char
            current.append(char)
        elif char in ")]}" and depth == 0:
            last = "".join(current).strip()
            if last:
                arguments.append(last)
            return arguments
        elif char == "," and depth == 0:
            arguments.append("".join(current).strip())
            current = []
        else:
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
            current.append(char)
        index += 1
    return None


def string_literal(argument: str) -> Tuple[bool, Optional[str]]:
    """(is a string literal, its text or None for an f-string)."""
    match = STRING_LITERAL_RE.match(argument)
    if not match:
        return False, None
    if "f" in match.group(1).lower():
        return True, None
    return True, match.group(2)[1:-1]


def path_argument(call: str, arguments: List[str]) -> Optional[str]:
    """The argument that holds the path: a path keyword, else the call's path
    position among the positional arguments; None when there is none."""
    positional = []
    for argument in arguments:
        keyword = KEYWORD_ARG_RE.match(argument)
        if not keyword:
            positional.append(argument)
        elif keyword.group(1) in PATH_KEYWORDS:
            return keyword.group(2).strip()
    position = 1 if call in SECOND_POSITIONAL_PATH_CALLS else 0
    return positional[position] if position < len(positional) else None


def literal_path(call: str, arguments: List[str]) -> Optional[str]:
    """The save call's path if it is a string literal, else None."""
    argument = path_argument(call, arguments)
    if argument is not None and call == "pickle.dump":
        # pickle.dump(obj, open("out.pkl", "wb")): the path is open's path argument.
        open_match = OPEN_CALL_RE.match(argument)
        open_arguments = call_arguments(argument, open_match.end() - 1) if open_match else None
        argument = path_argument("open", open_arguments) if open_arguments else None
    if argument is None:
        return None
    _, value = string_literal(argument)
    return value  # None for a non-literal or an f-string


def has_comment(line_text: str) -> bool:
    """Whether a line (or the start of one) holds a `#` outside string literals."""
    quote = ""
    index = 0
    while index < len(line_text):
        char = line_text[index]
        if quote:
            if char == "\\":
                index += 1
            elif char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char == "#":
            return True
        index += 1
    return False


def find_save_calls(source: str) -> List[Tuple[int, str, Optional[str]]]:
    """(1-based line, call name, literal path or None) for each save call in source."""
    calls = []
    for found in SAVE_CALL_RE.finditer(source):
        line_start = source.rfind("\n", 0, found.start()) + 1
        if has_comment(source[line_start:found.start()]):
            continue  # commented out
        arguments = call_arguments(source, found.end() - 1)
        path = literal_path(found.group(1), arguments) if arguments is not None else None
        line = source.count("\n", 0, found.start()) + 1
        calls.append((line, found.group(1), path))
    return calls


def notebook_save_calls(root: Path, path: str) -> List[Tuple[str, str, Optional[str]]]:
    """(writer, call, literal path or None) for the code cells of a notebook."""
    try:
        notebook = json.loads(read_text(root / path))
    except (ValueError, OSError):
        return []  # not a readable notebook (UnicodeDecodeError is a ValueError)
    calls = []
    writer = path
    for cell in notebook.get("cells", []):
        source = cell.get("source", "")
        if isinstance(source, list):
            source = "".join(source)
        if cell.get("cell_type") == "markdown":
            for line in source.splitlines():
                heading = MARKDOWN_HEADING_RE.match(line)
                if heading:
                    writer = f"{path}#{heading.group(1)}"
        elif cell.get("cell_type") == "code":
            for _, call, literal in find_save_calls(source):
                calls.append((writer, call, literal))
    return calls


def script_save_calls(root: Path, path: str) -> List[Tuple[str, str, Optional[str]]]:
    """(writer, call, literal path or None) for a .py or .R script."""
    try:
        source = read_text(root / path)
    except (UnicodeDecodeError, OSError):
        return []
    return [(f"{path}:{line}", call, literal) for line, call, literal in find_save_calls(source)]


def root_relative(root: Path, path: str) -> str:
    if posixpath.isabs(path):
        path = os.path.relpath(path, root).replace(os.sep, "/")
    return posixpath.normpath(path)


def resolve_output(root: Path, writer_path: str, literal: str, excludes: List[str]) -> Tuple[str, bool]:
    """(root-relative output path, exists): relative to the writer's dir if
    found there, else relative to the root. Excluded paths are not stat'ed."""
    from_writer = root_relative(root, posixpath.join(posixpath.dirname(writer_path), literal))
    if not is_excluded(from_writer, excludes) and os.path.isfile(root / from_writer):
        return from_writer, True
    from_root = root_relative(root, literal)
    return from_root, not is_excluded(from_root, excludes) and os.path.isfile(root / from_root)


def trace(root: Path, excludes: List[str]) -> Dict:
    _, paths = list_files(root, excludes)
    outputs = []
    unresolved = []
    traced_paths = set()
    for path in paths:
        extension = posixpath.splitext(path)[1].lower()
        if extension == ".ipynb":
            calls = notebook_save_calls(root, path)
        elif extension in SCRIPT_EXTENSIONS:
            calls = script_save_calls(root, path)
        else:
            continue
        for writer, call, literal in calls:
            if literal is None:
                unresolved.append({"writer": writer, "call": call, "reason": "non-literal path"})
                continue
            output, exists = resolve_output(root, path, literal, excludes)
            traced_paths.add(output)
            outputs.append({"output": output, "writer": writer, "call": call, "exists": exists})

    for path in paths:
        if posixpath.splitext(path)[1].lower() in DATA_EXTENSIONS and path not in traced_paths:
            outputs.append({"output": path, "writer": "untraced", "call": None, "exists": True})

    outputs.sort(key=lambda entry: (entry["output"], entry["writer"], entry["call"] or ""))
    unresolved.sort(key=lambda entry: (entry["writer"], entry["call"]))
    return {"outputs": outputs, "unresolved_calls": unresolved}


# ---------------------------------------------------------------------------
# changed


def index_file_path(root: Path, directory: str) -> str:
    """Root-relative path of a dir's index file ("" is the root)."""
    name = index_file_name(root / directory)
    return posixpath.join(directory, name) if directory else name


def block_status(root: Path, index_file: str) -> Tuple[str, Optional[Dict]]:
    """("none" | "clean" | "edited", the block or None) for an index file path."""
    path = root / index_file
    if not path.is_file():
        return "none", None
    try:
        block = find_block(read_text(path))
    except PoeIndexError as error:
        raise PoeIndexError(f"{index_file}: {error}")
    if block is None:
        return "none", None
    if block["hash"] is None or block["hash"] != block_hash(block["inner"]):
        return "edited", block
    return "clean", block


def recorded_commit(block: Optional[Dict]) -> Optional[str]:
    if block is None:
        return None
    for line in block["inner"].splitlines():
        match = COMMIT_LINE_RE.match(line)
        if match:
            return match.group(1)
    return None


def git_paths(root: Path, args: List[str]) -> List[str]:
    """NUL-separated paths printed by a git command run in root."""
    output = run_git(root, ["-c", "core.quotepath=off"] + args) or ""
    return [path for path in output.split("\0") if path]


def changed_files(root: Path, recorded: str, excludes: List[str]) -> List[str]:
    """Root-relative paths changed since `recorded`: commits, worktree, untracked."""
    paths = set()
    paths.update(git_paths(root, ["diff", "--name-only", "--no-renames", "--relative", "-z", recorded, "HEAD"]))
    paths.update(git_paths(root, ["diff", "--name-only", "--no-renames", "--relative", "-z", "HEAD"]))
    paths.update(git_paths(root, ["ls-files", "-z", "--others", "--exclude-standard"]))
    return sorted(path for path in paths if not is_ignored(path, excludes))


def deepest_area(path: str, areas: List[str]) -> str:
    """The deepest area containing path, or "" for the root."""
    best = ""
    for area in areas:
        if path.startswith(area + "/") and len(area) > len(best):
            best = area
    return best


def find_orphan_blocks(root: Path, paths: List[str], index_files: List[str]) -> List[str]:
    """CLAUDE.md / AGENTS.md files holding poe markers that are not the index
    file of the root or an area (nor a link to one)."""
    index_targets = {os.path.realpath(root / path) for path in index_files}
    orphans = []
    for path in paths:
        if posixpath.basename(path) not in INDEX_FILE_NAMES or path in index_files:
            continue
        if os.path.realpath(root / path) in index_targets:
            continue  # e.g. AGENTS.md linked to the CLAUDE.md that holds the block
        try:
            has_block = holds_block(root / path)
        except (UnicodeDecodeError, OSError):
            has_block = False
        if has_block:
            orphans.append(path)
    return sorted(orphans)


def changed(root: Path, area_args: List[str], excludes: List[str]) -> Dict:
    areas = sorted({normalise_exclude(area) for area in area_args})
    if "" in areas or "." in areas:
        raise PoeIndexError("the root is not an area; list only subdirectories")
    root_file = index_file_path(root, "")
    root_status, root_block = block_status(root, root_file)
    area_files = {area: index_file_path(root, area) for area in areas}
    area_status = {area: block_status(root, area_files[area])[0] for area in areas}

    in_git = is_git_work_tree(root)
    head = git_head(root) if in_git else None
    recorded = recorded_commit(root_block)
    full = (
        not in_git or head is None or recorded is None
        or run_git(root, ["rev-parse", "--verify", "--quiet", recorded + "^{commit}"]) is None
    )

    changed_areas = set()
    root_changed = full
    if full:
        changed_areas.update(areas)
    else:
        index_files = set(area_files.values()) | {root_file}
        for path in changed_files(root, recorded, excludes):
            if path in index_files:
                continue  # index blocks are tracked by their hash, not by git
            area = deepest_area(path, areas)
            if area:
                changed_areas.add(area)
            else:
                root_changed = True
    for area in areas:
        if area_status[area] == "none":
            changed_areas.add(area)
            root_changed = True  # the root map needs a line for it

    _, paths = list_files(root, excludes)
    return {
        "recorded": recorded,
        "head": head,
        "full": full,
        "root": {"index_file": root_file, "changed": root_changed, "block": root_status},
        "areas": [
            {"path": area, "index_file": area_files[area], "changed": area in changed_areas, "block": area_status[area]}
            for area in areas
        ],
        "orphan_blocks": find_orphan_blocks(root, paths, list(area_files.values()) + [root_file]),
    }


# ---------------------------------------------------------------------------
# CLI


def print_json(data: Dict) -> None:
    print(json.dumps(data, indent=2))


def require_root(path: str) -> Path:
    root = Path(path).resolve()
    if not root.is_dir():
        raise PoeIndexError(f"root directory not found: {path}")
    return root


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Mechanics for poe index mode.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="list files, propose areas, flag greenfield")
    scan_parser.add_argument("root")
    scan_parser.add_argument("--max-files", type=int, default=20)
    scan_parser.add_argument("--max-lines", type=int, default=3000)
    scan_parser.add_argument("--exclude", action="append", default=[])

    trace_parser = subparsers.add_parser("trace", help="map each output file to the code that writes it")
    trace_parser.add_argument("root")
    trace_parser.add_argument("--exclude", action="append", default=[])

    changed_parser = subparsers.add_parser("changed", help="areas changed since the recorded commit")
    changed_parser.add_argument("root")
    changed_parser.add_argument("--areas", nargs="*", required=True)
    changed_parser.add_argument("--exclude", action="append", default=[])

    write_parser = subparsers.add_parser("write", help="create, append or replace the poe block in a dir's index file")
    write_parser.add_argument("dir")
    write_parser.add_argument("content_file")
    write_parser.add_argument("--commit")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "scan":
            root = require_root(args.root)
            excludes = root_excludes(args.root, root, args.exclude)
            print_json(scan(root, args.max_files, args.max_lines, excludes))
        elif args.command == "trace":
            root = require_root(args.root)
            print_json(trace(root, root_excludes(args.root, root, args.exclude)))
        elif args.command == "changed":
            root = require_root(args.root)
            print_json(changed(root, args.areas, root_excludes(args.root, root, args.exclude)))
        elif args.command == "write":
            print_json(write_block(Path(args.dir), Path(args.content_file), args.commit))
    except (PoeIndexError, OSError, UnicodeDecodeError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
