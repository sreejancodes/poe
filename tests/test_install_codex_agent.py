import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "skills" / "poe" / "scripts"))

import install_codex_agent  # noqa: E402

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:
    try:
        import tomli as tomllib
    except ModuleNotFoundError:
        tomllib = None

AGENT_MD = REPO_ROOT / "agents" / "phase-worker.md"


def run_main(dest):
    """Run install_codex_agent.main with --dest and return (exit code, stdout)."""
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout):
        code = install_codex_agent.main(["--dest", str(dest)])
    return code, stdout.getvalue()


def read_source():
    """Return (frontmatter dict, body) of agents/phase-worker.md, parsed independently."""
    text = AGENT_MD.read_text(encoding="utf-8")
    _, frontmatter, body = text.split("---\n", 2)
    fields = {}
    for line in frontmatter.splitlines():
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip()
    return fields, body.strip()


@unittest.skipIf(tomllib is None, "needs tomllib (Python 3.11+) or tomli")
class InstallCodexAgentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dest = Path(self.tmp.name) / "agents"

    def tearDown(self):
        self.tmp.cleanup()

    def test_writes_valid_toml_matching_markdown(self):
        code, stdout = run_main(self.dest)
        output_path = self.dest / "phase-worker.toml"
        self.assertEqual(code, 0)
        self.assertEqual(stdout.strip(), str(output_path))

        data = tomllib.loads(output_path.read_text(encoding="utf-8"))
        fields, body = read_source()
        self.assertEqual(set(data), {"name", "description", "developer_instructions"})
        self.assertEqual(data["name"], fields["name"])
        self.assertEqual(data["description"], fields["description"])
        self.assertEqual(data["developer_instructions"], body)

    def test_rerun_overwrites(self):
        output_path = self.dest / "phase-worker.toml"
        self.dest.mkdir(parents=True)
        output_path.write_text("stale = true\n", encoding="utf-8")

        run_main(self.dest)
        first = output_path.read_text(encoding="utf-8")
        run_main(self.dest)
        second = output_path.read_text(encoding="utf-8")

        self.assertNotIn("stale", first)
        self.assertEqual(first, second)
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), ["phase-worker.toml"])

    def test_special_characters_round_trip(self):
        body = (
            'Say "hi" and \'bye\'.\n'
            "Path C:\\temp\\new and a trailing backslash \\\n"
            'Triple quotes """ inside and \'\'\' too.\n'
            "Tab\there, unicode é, control \x01 char.\n"
            'Ends with a quote"'
        )
        markdown = (
            "---\n"
            "name: phase-worker\n"
            'description: "Quoted \\ description with \'single\' quotes"\n'
            "---\n\n" + body + "\n"
        )
        data = tomllib.loads(install_codex_agent.build_agent_toml(markdown))
        self.assertEqual(data["name"], "phase-worker")
        self.assertEqual(data["description"], "Quoted \\ description with 'single' quotes")
        self.assertEqual(data["developer_instructions"], body)

    def test_missing_frontmatter_rejected(self):
        with self.assertRaises(ValueError):
            install_codex_agent.build_agent_toml("no frontmatter here\n")


if __name__ == "__main__":
    unittest.main()
