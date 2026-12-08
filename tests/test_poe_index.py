import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "skills" / "poe" / "scripts"))

import poe_index  # noqa: E402

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "index"
HAS_GIT = shutil.which("git") is not None


def run_main(argv):
    """Run poe_index.main and return (exit code, stdout, stderr)."""
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = poe_index.main([str(arg) for arg in argv])
    return code, stdout.getvalue(), stderr.getvalue()


def run_json(argv):
    code, stdout, stderr = run_main(argv)
    if code != 0:
        raise AssertionError(f"exit {code}: {stderr}")
    return json.loads(stdout)


def git(root, *args):
    subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.com"] + list(args),
        cwd=root, check=True, capture_output=True,
    )


def git_output(root, *args):
    return subprocess.run(["git"] + list(args), cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def sha12(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def clean_block_with_commit(text, commit):
    """A clean block recording any commit string (write --commit only stores real shas)."""
    return (
        f"<!-- poe:index start hash={sha12(text)} -->\n<!-- poe:index commit={commit} -->\n"
        f"{text}<!-- poe:index end -->\n"
    )


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp)

    def copy_fixture(self, name):
        target = self.temp / name
        shutil.copytree(FIXTURES / name, target)
        return target

    def git_commits(self, count):
        """Make self.temp a git repo with `count` empty commits; their shas, oldest first."""
        if not HAS_GIT:
            self.skipTest("git not installed")
        git(self.temp, "init", "-q")
        shas = []
        for number in range(count):
            git(self.temp, "commit", "-q", "--allow-empty", "-m", f"commit {number}")
            shas.append(git_output(self.temp, "rev-parse", "HEAD"))
        return shas


class ScanAreasTest(unittest.TestCase):
    def test_nested_area_gets_parent(self):
        result = run_json(["scan", FIXTURES / "code", "--max-files", "2"])
        self.assertEqual(result["areas"], [
            {"path": "src", "parent": "", "files": 6, "lines": 13},
            {"path": "src/io", "parent": "src", "files": 3, "lines": 6},
        ])

    def test_max_lines_counts_null_lines_as_zero(self):
        result = run_json(["scan", FIXTURES / "code", "--max-files", "100", "--max-lines", "0"])
        # data/ holds only a .csv (lines null -> 0), so it is not an area.
        self.assertEqual([area["path"] for area in result["areas"]], ["src", "src/io", "tests"])

    def test_default_thresholds_give_no_areas_on_small_tree(self):
        result = run_json(["scan", FIXTURES / "code"])
        self.assertEqual(result["areas"], [])

    def test_greenfield_flag(self):
        self.assertTrue(run_json(["scan", FIXTURES / "greenfield"])["greenfield"])
        self.assertFalse(run_json(["scan", FIXTURES / "code"])["greenfield"])

    def test_missing_root_is_an_error(self):
        code, stdout, stderr = run_main(["scan", FIXTURES / "no-such-dir"])
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("error", json.loads(stderr))


class ScanFilesTest(TempDirTest):
    def test_walk_outside_git(self):
        root = self.copy_fixture("code")
        result = run_json(["scan", root])
        self.assertFalse(result["git"])
        self.assertIsNone(result["head"])
        self.assertEqual(result["root"], str(root.resolve()))
        self.assertEqual(
            [entry["path"] for entry in result["files"]],
            ["README.md", "data/counts.csv", "main.py", "src/__init__.py", "src/core.py",
             "src/io/__init__.py", "src/io/read.py", "src/io/write.py", "src/util.py", "tests/test_core.py"],
        )

    def test_lines_null_for_binary_big_and_data_files(self):
        root = self.copy_fixture("code")
        (root / "blob.bin").write_bytes(b"abc\0def\n")
        (root / "big.txt").write_bytes(b"x\n" * (600 * 1024))
        (root / "plot.SVG").write_text("<svg>\n</svg>\n")
        (root / "no_newline.py").write_text("a = 1\nb = 2")
        files = {entry["path"]: entry for entry in run_json(["scan", root])["files"]}
        self.assertIsNone(files["blob.bin"]["lines"])
        self.assertIsNone(files["big.txt"]["lines"])
        self.assertEqual(files["big.txt"]["bytes"], 1200 * 1024)
        self.assertIsNone(files["plot.SVG"]["lines"])
        self.assertIsNone(files["data/counts.csv"]["lines"])
        self.assertEqual(files["data/counts.csv"]["bytes"], 19)
        self.assertEqual(files["main.py"]["lines"], 5)
        self.assertEqual(files["no_newline.py"]["lines"], 2)
        self.assertEqual(files["src/__init__.py"]["lines"], 0)

    def test_ignore_list_and_exclude(self):
        root = self.copy_fixture("code")
        extra = [
            "node_modules/pkg/index.js", "poe/task/plan.md", "src/__pycache__/core.pyc",
            "mypkg.egg-info/PKG-INFO", ".venv/lib/site.py", "build/out.txt", "src/dist/x.js",
            ".ipynb_checkpoints/nb.ipynb", ".pytest_cache/v", "secret/key.txt",
            "src/poe/kept.py",  # only a top-level poe/ is poe's task dir
        ]
        for path in extra:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text("x\n")
        result = run_json(["scan", root, "--exclude", "secret/", "--exclude", "./src/util.py"])
        paths = [entry["path"] for entry in result["files"]]
        self.assertEqual(
            paths,
            ["README.md", "data/counts.csv", "main.py", "src/__init__.py", "src/core.py",
             "src/io/__init__.py", "src/io/read.py", "src/io/write.py", "src/poe/kept.py", "tests/test_core.py"],
        )

    @unittest.skipUnless(HAS_GIT, "git not installed")
    def test_absolute_exclude_is_made_relative_to_root(self):
        root = self.copy_fixture("code")
        for exclude in (root / "src", root.resolve() / "src"):  # root as given and resolved
            paths = [entry["path"] for entry in run_json(["scan", root, "--exclude", exclude])["files"]]
            self.assertFalse([path for path in paths if path.startswith("src/")], paths)
            self.assertIn("main.py", paths)
        # An absolute path outside the root drops nothing (not read as the relative "src").
        paths = [entry["path"] for entry in run_json(["scan", root, "--exclude", "/src"])["files"]]
        self.assertIn("src/core.py", paths)
        result = run_json(["trace", root, "--exclude", root / "data"])
        self.assertEqual(result["outputs"], [])

    def test_git_listing(self):
        root = self.copy_fixture("code")
        git(root, "init", "-q")
        (root / ".gitignore").write_text("*.log\n")
        (root / "debug.log").write_text("noise\n")
        self.assertIsNone(run_json(["scan", root])["head"])  # no commit yet

        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "init")
        (root / "new.py").write_text("x = 1\n")  # untracked, not ignored
        (root / "main.py").unlink()  # tracked but deleted
        (root / "node_modules").mkdir()
        (root / "node_modules" / "a.js").write_text("x\n")
        result = run_json(["scan", root, "--exclude", "tests"])

        self.assertTrue(result["git"])
        self.assertRegex(result["head"], r"^[0-9a-f]{40}$")
        paths = [entry["path"] for entry in result["files"]]
        self.assertIn("new.py", paths)
        self.assertIn(".gitignore", paths)
        self.assertNotIn("debug.log", paths)
        self.assertNotIn("main.py", paths)
        self.assertNotIn("node_modules/a.js", paths)
        self.assertNotIn("tests/test_core.py", paths)
        self.assertEqual(paths, sorted(paths))

    @unittest.skipIf(os.name != "posix" or os.geteuid() == 0, "needs posix permissions, not root")
    def test_dangling_symlink_and_unreadable_files_do_not_crash(self):
        root = self.copy_fixture("code")
        (root / "gone.py").symlink_to(root / "missing.py")
        for name, text in (("secret.py", 'plt.savefig("s.svg")\n'), ("secret.ipynb", "{}"), ("CLAUDE.md", "x\n")):
            (root / "sub" / name).parent.mkdir(exist_ok=True)
            (root / "sub" / name).write_text(text)
            os.chmod(root / "sub" / name, 0)
        for use_git in (False, True):
            if use_git:
                self.git_commits(1)
            files = {entry["path"]: entry for entry in run_json(["scan", root])["files"]}
            self.assertNotIn("gone.py", files)
            self.assertIsNone(files["sub/secret.py"]["lines"])
            self.assertEqual(files["sub/secret.py"]["bytes"], len('plt.savefig("s.svg")\n'))
            self.assertEqual(run_json(["trace", root])["unresolved_calls"], [])
            self.assertEqual(run_json(["changed", root, "--areas", "src"])["orphan_blocks"], [])

    def test_gitignored_root_is_walked_as_not_git(self):
        self.git_commits(1)
        (self.temp / ".gitignore").write_text("out/\n")
        root = self.temp / "out"
        (root / "sub").mkdir(parents=True)
        (root / "make.py").write_text('df.to_csv("sub/table.csv")\n')
        (root / "sub" / "table.csv").write_text("a\n")
        result = run_json(["scan", root])
        self.assertFalse(result["git"])
        self.assertIsNone(result["head"])
        self.assertEqual([entry["path"] for entry in result["files"]], ["make.py", "sub/table.csv"])
        self.assertEqual(run_json(["trace", root])["outputs"], [
            {"output": "sub/table.csv", "writer": "make.py:1", "call": "to_csv", "exists": True},
        ])
        self.assertTrue(run_json(["changed", root, "--areas", "sub"])["full"])

    def test_greenfield_ignores_readme_license_and_instruction_files(self):
        root = self.copy_fixture("greenfield")
        for name in ("LICENSE", "CHANGELOG.md", "CLAUDE.md", "AGENTS.md", ".gitignore", "a.py", "b.py", "c.py"):
            (root / name).write_text("x\n")
        self.assertTrue(run_json(["scan", root])["greenfield"])
        (root / "d.py").write_text("x\n")
        self.assertFalse(run_json(["scan", root])["greenfield"])


class WriteTest(TempDirTest):
    def write_content(self, text, name="content.md"):
        path = self.temp / name
        path.write_text(text)
        return path

    def test_create(self):
        target = self.temp / "AGENTS.md"
        result = run_json(["write", self.temp, self.write_content("Hello index.\n\n\n")])
        expected_hash = sha12("Hello index.\n")
        self.assertEqual(result, {"file": target.as_posix(), "action": "created", "hash": expected_hash})
        self.assertEqual(
            target.read_text(),
            f"<!-- poe:index start hash={expected_hash} -->\nHello index.\n<!-- poe:index end -->\n",
        )

    def test_create_needs_parent_dir(self):
        target = self.temp / "missing" / "AGENTS.md"
        code, _, stderr = run_main(["write", target.parent, self.write_content("x")])
        self.assertEqual(code, 1)
        self.assertIn("error", json.loads(stderr))
        self.assertFalse(target.parent.exists())

    def test_append_keeps_prior_bytes(self):
        for prior, separator in (("User text.\n", "\n"), ("User text.", "\n\n"), ("User text.\n\n", "")):
            target = self.temp / "CLAUDE.md"
            target.write_bytes(prior.encode())
            result = run_json(["write", self.temp, self.write_content("Index.")])
            self.assertEqual(result["action"], "appended")
            after = target.read_bytes().decode()
            self.assertTrue(after.startswith(prior + separator + "<!-- poe:index start hash="), after)
            self.assertTrue(after.endswith("\nIndex.\n<!-- poe:index end -->\n"))
            target.unlink()

    def test_replace_keeps_outside_text_byte_identical(self):
        target = self.copy_fixture("existing") / "CLAUDE.md"
        before = target.read_bytes()
        start = before.index(b"<!-- poe:index start")
        end = before.index(b"<!-- poe:index end -->") + len(b"<!-- poe:index end -->")
        result = run_json(["write", target.parent, self.write_content("New index text.\nSecond line.\n")])
        self.assertEqual(result["action"], "replaced")

        after = target.read_bytes()
        new_end = after.index(b"<!-- poe:index end -->") + len(b"<!-- poe:index end -->")
        self.assertEqual(after[:start], before[:start])
        self.assertEqual(after[new_end:], before[end:])
        self.assertIn(b"New index text.\nSecond line.\n<!-- poe:index end -->", after)
        self.assertNotIn(b"Old index text.", after)

    def test_stored_hash_matches_recompute(self):
        target = self.copy_fixture("existing") / "CLAUDE.md"
        result = run_json(["write", target.parent, self.write_content("Some text.\n")])
        block = poe_index.find_block(target.read_text())
        self.assertEqual(block["hash"], result["hash"])
        self.assertEqual(block["hash"], sha12(block["inner"]))
        self.assertEqual(block["inner"], "Some text.\n")

    def test_second_identical_write_is_unchanged(self):
        target = self.copy_fixture("existing") / "CLAUDE.md"
        content = self.write_content("Stable text.\n")
        sha = self.git_commits(1)[0]
        first = run_json(["write", target.parent, content, "--commit", sha])
        bytes_after_first = target.read_bytes()
        mtime_after_first = target.stat().st_mtime_ns
        second = run_json(["write", target.parent, content, "--commit", sha])
        self.assertEqual(second["action"], "unchanged")
        self.assertEqual(second["hash"], first["hash"])
        self.assertEqual(target.read_bytes(), bytes_after_first)
        self.assertEqual(target.stat().st_mtime_ns, mtime_after_first)

    def test_commit_line_is_first_content_line_and_not_hashed(self):
        target = self.temp / "AGENTS.md"
        sha = self.git_commits(1)[0]
        result = run_json(["write", self.temp, self.write_content("Body.\n"), "--commit", sha])
        inner = f"<!-- poe:index commit={sha} -->\nBody.\n"
        self.assertEqual(result["hash"], sha12("Body.\n"))
        self.assertEqual(
            target.read_text(),
            f"<!-- poe:index start hash={result['hash']} -->\n{inner}<!-- poe:index end -->\n",
        )

    def test_block_without_hash_is_replaced(self):
        target = self.temp / "CLAUDE.md"
        target.write_text("Top.\n<!-- poe:index start -->\nHand made.\n<!-- poe:index end -->\nBottom.\n")
        result = run_json(["write", self.temp, self.write_content("Hand made.\n")])
        self.assertEqual(result["action"], "replaced")
        self.assertEqual(
            target.read_text(),
            f"Top.\n<!-- poe:index start hash={sha12('Hand made.' + chr(10))} -->\nHand made.\n"
            "<!-- poe:index end -->\nBottom.\n",
        )

    def test_broken_markers_leave_file_unchanged(self):
        start = "<!-- poe:index start hash=000000000000 -->\n"
        end = "<!-- poe:index end -->\n"
        broken_texts = {
            "start without end": None,  # the fixture file
            "end without start": "Text.\n" + end,
            "two starts": start + "a\n" + start + "b\n" + end,
            "two ends": start + "a\n" + end + end,
            "end before start": end + "a\n" + start,
        }
        fixture_text = (FIXTURES / "existing" / "CLAUDE.broken.md").read_text()
        content = self.write_content("New.\n")
        for case, text in broken_texts.items():
            for name in ("CLAUDE.md", "AGENTS.md"):
                with self.subTest(case=case, name=name):
                    target = self.temp / name
                    target.write_text(fixture_text if text is None else text)
                    before = target.read_bytes()
                    code, stdout, stderr = run_main(["write", self.temp, content])
                    self.assertEqual(code, 1)
                    self.assertEqual(stdout, "")
                    self.assertIn(target.as_posix(), json.loads(stderr)["error"])
                    self.assertEqual(target.read_bytes(), before)
                    target.unlink()

    def test_commit_outside_git_is_an_error(self):
        target = self.temp / "AGENTS.md"
        code, _, stderr = run_main(["write", self.temp, self.write_content("Body.\n"), "--commit", "HEAD"])
        self.assertEqual(code, 1)
        self.assertIn("error", json.loads(stderr))
        self.assertFalse(target.exists())

    def test_content_with_markers_is_refused(self):
        target = self.temp / "AGENTS.md"
        code, _, stderr = run_main(["write", self.temp, self.write_content("a\n<!-- poe:index end -->\n")])
        self.assertEqual(code, 1)
        self.assertIn("error", json.loads(stderr))
        self.assertFalse(target.exists())


class WriteCommitOnlyTest(TempDirTest):
    """A --commit write with unchanged content only swaps the commit line."""

    def setUp(self):
        super().setUp()
        self.shas = self.git_commits(3)

    def write_content(self, text):
        path = self.temp / "content.md"
        path.write_text(text)
        return path

    def root_block_status(self, root):
        return run_json(["changed", root, "--areas", "sub"])["root"]["block"]

    def test_hash_ignores_commit_line(self):
        self.assertEqual(
            poe_index.block_hash("<!-- poe:index commit=abc123 -->\nBody.\n"),
            poe_index.block_hash("Body.\n"),
        )
        self.assertEqual(poe_index.block_hash("Body.\n"), sha12("Body.\n"))

    def test_clean_block_stays_clean(self):
        target = self.temp / "AGENTS.md"
        content = self.write_content("Body.\n")
        first = run_json(["write", self.temp, content, "--commit", self.shas[0]])
        second = run_json(["write", self.temp, content, "--commit", self.shas[1]])
        self.assertEqual(second["action"], "replaced")
        self.assertEqual(second["hash"], first["hash"])
        self.assertEqual(
            target.read_text(),
            f"<!-- poe:index start hash={first['hash']} -->\n<!-- poe:index commit={self.shas[1]} -->\nBody.\n"
            "<!-- poe:index end -->\n",
        )
        self.assertEqual(self.root_block_status(self.temp), "clean")

    def test_hand_edited_block_stays_edited(self):
        target = self.temp / "AGENTS.md"
        first = run_json(["write", self.temp, self.write_content("Body.\n"), "--commit", self.shas[0]])
        target.write_text(target.read_text().replace("Body.", "Body, edited by hand."))
        self.assertEqual(self.root_block_status(self.temp), "edited")

        result = run_json(["write", self.temp, self.write_content("Body, edited by hand.\n"), "--commit", self.shas[1]])
        self.assertEqual(result["action"], "replaced")
        self.assertEqual(result["hash"], first["hash"])  # the stored hash, not the new content's
        text = target.read_text()
        self.assertTrue(text.startswith(f"<!-- poe:index start hash={first['hash']} -->\n"), text)
        self.assertIn(f"<!-- poe:index commit={self.shas[1]} -->\nBody, edited by hand.\n", text)
        self.assertEqual(self.root_block_status(self.temp), "edited")

    def test_block_without_hash_keeps_no_hash(self):
        target = self.temp / "CLAUDE.md"
        target.write_text("Top.\n<!-- poe:index start -->\nHand made.\n<!-- poe:index end -->\nBottom.\n")
        result = run_json(["write", self.temp, self.write_content("Hand made.\n"), "--commit", self.shas[2]])
        self.assertEqual(result["action"], "replaced")
        self.assertIsNone(result["hash"])  # no hash stored in the start marker
        self.assertEqual(
            target.read_text(),
            f"Top.\n<!-- poe:index start -->\n<!-- poe:index commit={self.shas[2]} -->\nHand made.\n"
            "<!-- poe:index end -->\nBottom.\n",
        )
        self.assertEqual(self.root_block_status(self.temp), "edited")

    def test_commit_revision_is_stored_as_full_sha(self):
        target = self.temp / "AGENTS.md"
        run_json(["write", self.temp, self.write_content("Body.\n"), "--commit", "HEAD"])
        self.assertIn(f"<!-- poe:index commit={self.shas[2]} -->\n", target.read_text())
        run_json(["write", self.temp, self.write_content("Body.\n"), "--commit", self.shas[0][:7]])
        self.assertIn(f"<!-- poe:index commit={self.shas[0]} -->\n", target.read_text())

    def test_unresolvable_commit_is_an_error_and_file_unchanged(self):
        target = self.temp / "CLAUDE.md"
        target.write_text("User text.\n")
        for revision in ("no-such-ref", "0" * 40):
            code, stdout, stderr = run_main(["write", self.temp, self.write_content("Body.\n"), "--commit", revision])
            self.assertEqual(code, 1)
            self.assertEqual(stdout, "")
            self.assertIn("error", json.loads(stderr))
            self.assertEqual(target.read_text(), "User text.\n")

    def test_changed_content_with_commit_rehashes(self):
        target = self.temp / "AGENTS.md"
        run_json(["write", self.temp, self.write_content("Old.\n"), "--commit", self.shas[0]])
        result = run_json(["write", self.temp, self.write_content("New.\n"), "--commit", self.shas[1]])
        self.assertEqual(result["hash"], sha12("New.\n"))
        self.assertTrue(target.read_text().startswith(f"<!-- poe:index start hash={sha12('New.' + chr(10))} -->"))


class IndexFileTest(TempDirTest):
    """write picks the dir's index file: block holder > CLAUDE.md > AGENTS.md > new AGENTS.md."""

    BLOCK = "<!-- poe:index start hash=000000000000 -->\nOld.\n<!-- poe:index end -->\n"

    def write(self, text="New.\n"):
        content = self.temp / "content.md"
        content.write_text(text)
        return run_json(["write", self.root, content])

    def setUp(self):
        super().setUp()
        self.root = self.temp / "project"
        self.root.mkdir()
        self.claude_md = self.root / "CLAUDE.md"
        self.agents_md = self.root / "AGENTS.md"

    def test_neither_file_creates_agents_md(self):
        result = self.write()
        self.assertEqual((result["file"], result["action"]), (self.agents_md.as_posix(), "created"))
        self.assertFalse(self.claude_md.exists())

    def test_only_claude_md_is_used(self):
        self.claude_md.write_text("User text.\n")
        result = self.write()
        self.assertEqual((result["file"], result["action"]), (self.claude_md.as_posix(), "appended"))
        self.assertFalse(self.agents_md.exists())

    def test_only_agents_md_is_used(self):
        self.agents_md.write_text("User text.\n")
        result = self.write()
        self.assertEqual((result["file"], result["action"]), (self.agents_md.as_posix(), "appended"))
        self.assertFalse(self.claude_md.exists())

    def test_block_in_claude_md_beside_agents_md(self):
        self.claude_md.write_text("User.\n" + self.BLOCK)
        self.agents_md.write_text("Agents user text.\n")
        result = self.write()
        self.assertEqual((result["file"], result["action"]), (self.claude_md.as_posix(), "replaced"))
        self.assertEqual(self.agents_md.read_text(), "Agents user text.\n")

    def test_both_files_without_block_use_claude_md(self):
        self.claude_md.write_text("Claude user text.\n")
        self.agents_md.write_text("Agents user text.\n")
        result = self.write()
        self.assertEqual((result["file"], result["action"]), (self.claude_md.as_posix(), "appended"))
        self.assertEqual(self.agents_md.read_text(), "Agents user text.\n")

    def test_block_in_agents_md_beside_claude_md(self):
        self.claude_md.write_text("Claude user text.\n")
        self.agents_md.write_text("User.\n" + self.BLOCK)
        result = self.write()
        self.assertEqual((result["file"], result["action"]), (self.agents_md.as_posix(), "replaced"))
        self.assertIn("New.\n<!-- poe:index end -->", self.agents_md.read_text())
        self.assertEqual(self.claude_md.read_text(), "Claude user text.\n")

    def test_path_that_is_not_a_dir_is_an_error(self):
        self.claude_md.write_text("User text.\n")
        content = self.temp / "content.md"
        content.write_text("New.\n")
        code, stdout, stderr = run_main(["write", self.claude_md, content])
        self.assertEqual((code, stdout), (1, ""))
        self.assertIn("not a directory", json.loads(stderr)["error"])
        self.assertEqual(self.claude_md.read_text(), "User text.\n")

    def test_changed_reads_block_from_agents_md_and_reports_agents_md_orphans(self):
        (self.root / "src").mkdir()
        (self.root / "src" / "CLAUDE.md").write_text("Area user text.\n")
        (self.root / "src" / "AGENTS.md").write_text(clean_block_with_commit("Area.\n", "abc123"))
        (self.root / "old").mkdir()
        (self.root / "old" / "AGENTS.md").write_text(self.BLOCK)
        self.claude_md.write_text(self.BLOCK)
        self.agents_md.write_text(self.BLOCK)  # beside a CLAUDE.md block: CLAUDE.md wins
        result = run_json(["changed", self.root, "--areas", "src"])
        self.assertEqual(result["root"]["index_file"], "CLAUDE.md")
        self.assertEqual(result["areas"][0]["index_file"], "src/AGENTS.md")
        self.assertEqual(result["areas"][0]["block"], "clean")
        self.assertEqual(result["orphan_blocks"], ["AGENTS.md", "old/AGENTS.md"])

    @unittest.skipIf(os.name != "posix", "needs symlinks")
    def test_agents_md_linked_to_claude_md_is_not_an_orphan(self):
        self.claude_md.write_text("User.\n" + self.BLOCK)
        self.agents_md.symlink_to("CLAUDE.md")
        result = self.write()
        self.assertEqual((result["file"], result["action"]), (self.claude_md.as_posix(), "replaced"))
        self.assertTrue(self.agents_md.is_symlink())
        self.assertEqual(run_json(["changed", self.root, "--areas"])["orphan_blocks"], [])


class TraceTest(unittest.TestCase):
    def setUp(self):
        self.result = run_json(["trace", FIXTURES / "analysis"])
        self.outputs = {entry["output"]: entry for entry in self.result["outputs"]}

    def test_literal_saves_have_notebook_heading_or_script_line(self):
        self.assertEqual(self.outputs["figures/umap.svg"], {
            "output": "figures/umap.svg", "writer": "notebooks/clust.ipynb#UMAP", "call": "savefig", "exists": True,
        })
        self.assertEqual(self.outputs["tables/markers.csv"], {
            "output": "tables/markers.csv", "writer": "notebooks/clust.ipynb#Markers", "call": "to_csv",
            "exists": False,
        })
        self.assertEqual(self.outputs["data/counts.parquet"], {
            "output": "data/counts.parquet", "writer": "scripts/prep.py:4", "call": "to_parquet", "exists": False,
        })

    def test_f_string_is_unresolved_and_its_file_untraced(self):
        self.assertEqual(self.result["unresolved_calls"], [
            {"writer": "notebooks/clust.ipynb#Loop", "call": "savefig", "reason": "non-literal path"},
        ])
        self.assertEqual(self.outputs["figures/loop_1.svg"], {
            "output": "figures/loop_1.svg", "writer": "untraced", "call": None, "exists": True,
        })
        self.assertEqual(self.outputs["data/counts.csv"]["writer"], "untraced")

    def test_commented_call_ignored_and_outputs_sorted(self):
        self.assertNotIn("figures/old.svg", self.outputs)
        self.assertEqual(
            [entry["output"] for entry in self.result["outputs"]],
            ["data/counts.csv", "data/counts.parquet", "figures/loop_1.svg", "figures/umap.svg",
             "tables/markers.csv"],
        )


class TraceCallsTest(TempDirTest):
    def trace_script(self, source, name="run.py"):
        (self.temp / name).write_text(source)
        return run_json(["trace", self.temp])

    def test_root_relative_fallback_and_call_forms(self):
        (self.temp / "out").mkdir()
        (self.temp / "out" / "a.rds").write_text("x\n")
        (self.temp / "sub").mkdir()
        (self.temp / "sub" / "run.R").write_text(
            'saveRDS(obj, "out/a.rds")\n'
            'write.csv(df, file = "out/b.csv", row.names = FALSE)\n'
            'ggsave(\n  filename = "out/c.pdf",\n  plot = p\n)\n'
        )
        (self.temp / "run.py").write_text(
            'import pickle\n'
            'np.save(r"out/d.npy", arr)\n'
            'pickle.dump(obj, open("out/e.pkl", "wb"))\n'
            'df.to_csv(out_path, sep=",")\n'
        )
        result = run_json(["trace", self.temp])
        found = {(entry["output"], entry["writer"], entry["call"], entry["exists"]) for entry in result["outputs"]}
        self.assertEqual(found, {
            ("out/a.rds", "sub/run.R:1", "saveRDS", True),  # not in sub/, found from the root
            ("out/b.csv", "sub/run.R:2", "write.csv", False),
            ("out/c.pdf", "sub/run.R:3", "ggsave", False),
            ("out/d.npy", "run.py:2", "np.save", False),
            ("out/e.pkl", "run.py:3", "pickle.dump", False),
        })
        self.assertEqual(result["unresolved_calls"], [
            {"writer": "run.py:4", "call": "to_csv", "reason": "non-literal path"},
        ])

    def traced(self, result):
        return {(entry["output"], entry["writer"], entry["call"]) for entry in result["outputs"]}

    def test_path_is_the_path_argument_only(self):
        (self.temp / "run.R").write_text(
            'write.csv(df, "r/a.csv")\n'
            'saveRDS(obj, paste0(dir, "/b.rds"))\n'
            'write_csv(file = "r/c.csv", df)\n'
            'ggsave("r/d.pdf", p)\n'
        )
        result = self.trace_script(
            'df.to_excel(writer, "Sheet1")\n'
            'df.to_excel(excel_writer="py/e.xlsx")\n'
            'pickle.dump("not a path", handle)\n'
            'pickle.dump(obj, file=open(name, "wb"))\n'
            'np.save(arr_name, "py/f.npy")\n'
        )
        self.assertEqual(self.traced(result), {
            ("r/a.csv", "run.R:1", "write.csv"),
            ("r/c.csv", "run.R:3", "write_csv"),
            ("r/d.pdf", "run.R:4", "ggsave"),
            ("py/e.xlsx", "run.py:2", "to_excel"),
        })
        self.assertEqual(result["unresolved_calls"], [
            {"writer": "run.R:2", "call": "saveRDS", "reason": "non-literal path"},
            {"writer": "run.py:1", "call": "to_excel", "reason": "non-literal path"},
            {"writer": "run.py:3", "call": "pickle.dump", "reason": "non-literal path"},
            {"writer": "run.py:4", "call": "pickle.dump", "reason": "non-literal path"},
            {"writer": "run.py:5", "call": "np.save", "reason": "non-literal path"},
        ])

    def test_hash_inside_string_is_not_a_comment(self):
        result = self.trace_script(
            'ax.set_title("#cells"); plt.savefig("fig2.png")\n'
            "x = '#'  # plt.savefig(\"old.png\")\n"
        )
        self.assertEqual(self.traced(result), {("fig2.png", "run.py:1", "savefig")})
        self.assertEqual(result["unresolved_calls"], [])

    def test_comment_inside_multiline_call_is_skipped(self):
        result = self.trace_script(
            'plt.savefig("fig.png",  # don\'t crop\n    dpi=300)\n'
            'write.csv(df,  # "quoted" note, with comma\n  "tab.csv")\n'
        )
        self.assertEqual(self.traced(result), {("fig.png", "run.py:1", "savefig"), ("tab.csv", "run.py:3", "write.csv")})
        self.assertEqual(result["unresolved_calls"], [])

    def test_excluded_paths_are_skipped(self):
        (self.temp / "secret").mkdir()
        (self.temp / "secret" / "plot.png").write_bytes(b"x")
        (self.temp / "secret" / "make.py").write_text('plt.savefig("other.svg")\n')
        result = run_json(["trace", self.temp, "--exclude", "secret"])
        self.assertEqual(result, {"outputs": [], "unresolved_calls": []})


@unittest.skipUnless(HAS_GIT, "git not installed")
class ChangedTest(TempDirTest):
    AREAS = ["src", "src/io", "tests"]

    def setUp(self):
        super().setUp()
        self.root = self.copy_fixture("code")
        git(self.root, "init", "-q")
        self.commit_all("init")

    def commit_all(self, message):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", message)

    def head(self):
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.root, check=True, capture_output=True, text=True,
        ).stdout.strip()

    def write_block(self, rel_dir, text, commit=None):
        content = self.temp / "content.md"
        content.write_text(text)
        argv = ["write", self.root / rel_dir, content] + (["--commit", commit] if commit else [])
        return run_json(argv)

    def index(self, areas=None):
        """Write a block for each area and the root (with the current HEAD)."""
        for area in (self.AREAS if areas is None else areas):
            self.write_block(area, f"Area {area}.\n")
        self.write_block("", "Root.\n", commit=self.head())

    def changed(self, *extra):
        return run_json(["changed", self.root, "--areas"] + self.AREAS + list(extra))

    def changed_areas(self, result):
        return [area["path"] for area in result["areas"] if area["changed"]]

    def test_no_recorded_commit_is_full(self):
        result = self.changed()
        self.assertTrue(result["full"])
        self.assertIsNone(result["recorded"])
        self.assertEqual(result["head"], self.head())
        self.assertEqual(result["root"], {"index_file": "AGENTS.md", "changed": True, "block": "none"})
        self.assertEqual(result["areas"], [
            {"path": "src", "index_file": "src/AGENTS.md", "changed": True, "block": "none"},
            {"path": "src/io", "index_file": "src/io/AGENTS.md", "changed": True, "block": "none"},
            {"path": "tests", "index_file": "tests/AGENTS.md", "changed": True, "block": "none"},
        ])
        self.assertEqual(result["orphan_blocks"], [])

    def test_fresh_index_has_nothing_changed(self):
        self.index()
        result = self.changed()
        self.assertFalse(result["full"])
        self.assertEqual(result["recorded"], self.head())
        self.assertEqual(result["root"], {"index_file": "AGENTS.md", "changed": False, "block": "clean"})
        self.assertEqual(self.changed_areas(result), [])
        self.assertEqual({area["block"] for area in result["areas"]}, {"clean"})

        self.commit_all("add index")  # committing the index files changes nothing either
        result = self.changed()
        self.assertFalse(result["root"]["changed"])
        self.assertEqual(self.changed_areas(result), [])

    def test_edit_in_area_marks_deepest_area_only(self):
        self.index()
        (self.root / "src" / "io" / "read.py").write_text("changed = True\n")
        result = self.changed()
        self.assertEqual(self.changed_areas(result), ["src/io"])
        self.assertFalse(result["root"]["changed"])

        self.commit_all("edit")  # committed changes count too
        (self.root / "src" / "core.py").write_text("changed = True\n")
        self.assertEqual(self.changed_areas(self.changed()), ["src", "src/io"])

    def test_edit_root_level_file_marks_root_only(self):
        self.index()
        (self.root / "main.py").write_text("changed = True\n")
        (self.root / "data" / "new.csv").write_text("a\n")  # data/ is not an area
        result = self.changed()
        self.assertTrue(result["root"]["changed"])
        self.assertEqual(self.changed_areas(result), [])

    def test_untracked_file_counts(self):
        self.index()
        (self.root / "tests" / "test_new.py").write_text("x = 1\n")
        self.assertEqual(self.changed_areas(self.changed()), ["tests"])

    def test_excluded_change_is_ignored(self):
        self.index()
        (self.root / "tests" / "test_new.py").write_text("x = 1\n")
        self.assertEqual(self.changed_areas(self.changed("--exclude", "tests/test_new.py")), [])

    def test_area_without_block_marks_area_and_root(self):
        self.index(areas=["src", "src/io"])
        result = self.changed()
        self.assertEqual(self.changed_areas(result), ["tests"])
        self.assertEqual(result["areas"][2]["block"], "none")
        self.assertTrue(result["root"]["changed"])

    def test_hand_edit_inside_block_is_edited_not_changed(self):
        self.index()
        index_file = self.root / "src" / "AGENTS.md"
        index_file.write_text(index_file.read_text().replace("Area src.", "Area src, see core.py."))
        result = self.changed()
        self.assertEqual(result["areas"][0], {"path": "src", "index_file": "src/AGENTS.md", "changed": False,
                                              "block": "edited"})
        self.assertFalse(result["root"]["changed"])

    def test_block_without_hash_is_edited(self):
        self.index()
        (self.root / "tests" / "AGENTS.md").write_text("<!-- poe:index start -->\nTests.\n<!-- poe:index end -->\n")
        self.assertEqual(self.changed()["areas"][2]["block"], "edited")

    def test_orphan_block_reported_and_does_not_mark_root(self):
        self.write_block("data", "Old area.\n")
        self.commit_all("old area")
        self.index()
        result = self.changed()
        self.assertEqual(result["orphan_blocks"], ["data/AGENTS.md"])
        self.assertFalse(result["root"]["changed"])
        self.assertEqual(self.changed_areas(result), [])

    def test_broken_markers_are_an_error(self):
        self.index()
        (self.root / "src" / "AGENTS.md").write_text("<!-- poe:index start -->\nno end\n")
        code, stdout, stderr = run_main(["changed", self.root, "--areas"] + self.AREAS)
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("error", json.loads(stderr))

    def test_unknown_recorded_commit_is_full(self):
        self.index()
        (self.root / "AGENTS.md").write_text(clean_block_with_commit("Root.\n", "0" * 40))
        result = self.changed()
        self.assertTrue(result["full"])
        self.assertEqual(result["recorded"], "0" * 40)
        self.assertTrue(result["root"]["changed"])
        self.assertEqual(self.changed_areas(result), self.AREAS)


class ChangedNoGitTest(TempDirTest):
    def test_non_git_dir_is_full(self):
        root = self.copy_fixture("code")
        (root / "CLAUDE.md").write_text(clean_block_with_commit("Root.\n", "abc123"))
        result = run_json(["changed", root, "--areas", "src"])
        self.assertTrue(result["full"])
        self.assertIsNone(result["head"])
        self.assertEqual(result["recorded"], "abc123")
        self.assertEqual(result["root"], {"index_file": "CLAUDE.md", "changed": True, "block": "clean"})
        self.assertEqual(result["areas"], [
            {"path": "src", "index_file": "src/AGENTS.md", "changed": True, "block": "none"},
        ])

    def test_empty_area_list_is_allowed(self):
        # A small project with no areas: index is the root block only.
        root = self.copy_fixture("code")
        result = run_json(["changed", root, "--areas"])
        self.assertEqual(result["areas"], [])
        self.assertTrue(result["root"]["changed"])


if __name__ == "__main__":
    unittest.main()
