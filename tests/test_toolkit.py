import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
VERIFY = SKILLS / "safe-refactor/scripts/verify_relocation.py"
PREPARE = ROOT / "evals/prepare_case.py"


def cli(script, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(script), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8", check=False,
    )


def contents(root):
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob("*") if path.is_file()}


class RelocationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.base, self.target = self.root / "base", self.root / "target"
        self.base.mkdir()
        self.target.mkdir()
        self.recipe = self.root / "recipe.json"

    def write(self, root, files):
        for name, data in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def run_recipe(self, operations):
        self.recipe.write_text(json.dumps({"version": 1, "operations": operations}), encoding="utf-8")
        return self.verify()

    def verify(self):
        return cli(VERIFY, "--base", self.base, "--target", self.target, "--recipe", self.recipe)

    def test_repeatable_pass_and_input_files_unchanged(self):
        self.write(self.base, {
            "legacy.bin": b"\x00\xff", "handlers.py": b"ROOT\nBLOCK\n", "parsers.py": b"TAIL\n",
            "entry.py": b"from handlers import parse\n", "untouched.txt": b"same\n",
        })
        self.write(self.target, {
            "lib/core.bin": b"\x00\xff", "handlers.py": b"ROOT\n", "parsers.py": b"BLOCK\nTAIL\n",
            "entry.py": b"from parsers import parse\n", "untouched.txt": b"same\n",
        })
        before, after = contents(self.base), contents(self.target)
        first = self.run_recipe([
            {"op": "move-file", "from": "legacy.bin", "to": "lib/core.bin"},
            {"op": "move-block", "from": "handlers.py", "to": "parsers.py", "text": "BLOCK\n", "before": "TAIL"},
            {"op": "replace-reference", "path": "entry.py", "old": "from handlers import parse", "new": "from parsers import parse"},
        ])
        recipe_bytes = self.recipe.read_bytes()
        second = self.verify()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(first.stdout, second.stdout)
        self.assertIn("PASS: 3 operations reproduced 5 files", first.stdout)
        self.assertEqual(contents(self.base), before)
        self.assertEqual(contents(self.target), after)
        self.assertEqual(self.recipe.read_bytes(), recipe_bytes)

    def test_split_new_file_default_append(self):
        self.write(self.base, {"before.txt": b"one\ntwo\n"})
        self.write(self.target, {"before.txt": b"", "new.txt": b"one\ntwo\n"})
        result = self.run_recipe([
            {"op": "move-block", "from": "before.txt", "to": "new.txt", "text": "one\n"},
            {"op": "move-block", "from": "before.txt", "to": "new.txt", "text": "two\n"},
        ])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_residual_reports_changed_missing_and_extra(self):
        self.write(self.base, {"legacy.py": b"return 1\n", "keep.txt": b"base\n"})
        self.write(self.target, {"core.py": b"return 2\n", "extra.txt": b"extra\n"})
        result = self.run_recipe([{"op": "move-file", "from": "legacy.py", "to": "core.py"}])
        self.assertEqual(result.returncode, 1, result.stderr)
        for text in ("RESIDUAL", "content differs: 'core.py'", "missing from target: 'keep.txt'", "extra in target: 'extra.txt'"):
            self.assertIn(text, result.stdout)

    def test_invalid_or_ambiguous_operations_fail_closed(self):
        self.write(self.base, {"source.txt": b"aaa\n", "target.txt": b"anchor\nanchor\n"})
        cases = (
            ({"op": "move-file", "from": "source.txt", "to": "../escape.txt"}, "invalid relative path"),
            ({"op": "move-file", "from": "source.txt", "to": "target.txt"}, "new target"),
            ({"op": "move-file", "from": "source.txt", "to": "target.txt/child"}, "file/directory collision"),
            ({"op": "move-block", "from": "source.txt", "to": "target.txt", "text": "aa"}, "exactly once"),
            ({"op": "move-block", "from": "source.txt", "to": "target.txt", "text": "aaa", "before": "anchor"}, "anchor"),
            ({"op": "replace-reference", "path": "source.txt", "old": "aaa\n", "new": "different"}, "single-line"),
            ({"op": "exec", "command": "never run"}, "unknown operation"),
        )
        for operation, message in cases:
            with self.subTest(operation=operation):
                result = self.run_recipe([operation])
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn("UNSUPPORTED: operation 1:", result.stderr)
                self.assertIn(message, result.stderr)
        self.assertFalse((self.root / "escape.txt").exists())

    def test_symlink_and_duplicate_keys_are_rejected(self):
        self.write(self.base, {"source.txt": b"hello"})
        (self.target / "link.txt").symlink_to(self.base / "source.txt")
        result = self.run_recipe([{"op": "move-file", "from": "source.txt", "to": "link.txt"}])
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("not a regular file", result.stderr)
        self.recipe.write_text('{"version":1,"version":1,"operations":[]}', encoding="utf-8")
        result = self.verify()
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("duplicate recipe key", result.stderr)


class PackageTests(unittest.TestCase):
    def test_six_lightweight_skills_and_local_links(self):
        descriptors = sorted(SKILLS.glob("*/SKILL.md"))
        self.assertEqual(len(descriptors), 6)
        self.assertEqual(set(SKILLS.iterdir()), {path.parent for path in descriptors})
        for path in descriptors:
            with self.subTest(skill=path.parent.name):
                raw = path.read_text(encoding="utf-8")
                match = re.match(r"^---\nname: ([a-z0-9]+(?:-[a-z0-9]+)*)\ndescription: ([^\n]+)\n---\n", raw)
                self.assertIsNotNone(match)
                self.assertEqual(match[1], path.parent.name)
                self.assertLessEqual(len(match[2]), 1024)
                self.assertLessEqual(len(raw.splitlines()), 45)
                self.assertLessEqual(len(raw.encode("utf-8")), 4500)
                self.assertNotRegex(raw, r"(?i)sglang|cuda|ml[ _-]*infra")
        for path in [ROOT / "README.md", ROOT / "evals/README.md", *SKILLS.rglob("*.md")]:
            for link in re.findall(r"\]\(([^) ]+)\)", path.read_text(encoding="utf-8")):
                if not link.startswith(("#", "https://")):
                    with self.subTest(file=path, link=link):
                        self.assertTrue((path.parent / link.split("#", 1)[0]).exists())

    def test_all_evaluation_cases_materialize_without_overwriting(self):
        cases = json.loads((ROOT / "evals/cases.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cases), 12)
        self.assertEqual(len({case["id"] for case in cases}), 12)
        for directory in SKILLS.iterdir():
            self.assertEqual(sum(case["skill"] == directory.name for case in cases), 2)
        listed = cli(PREPARE, "list")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(listed.stdout.splitlines(), [f"{case['id']}: {case['skill']}" for case in cases])
        with tempfile.TemporaryDirectory() as temporary:
            for case in cases:
                with self.subTest(case=case["id"]):
                    dest = Path(temporary) / case["id"]
                    self.assertTrue(case["expected"] and case["forbidden"])
                    result = cli(PREPARE, "prepare", case["id"], dest)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), case["prompt"])
                    expected = {name: data.encode("utf-8") for name, data in case["files"].items()}
                    self.assertEqual(contents(dest), expected)
                    rubric = cli(PREPARE, "rubric", case["id"])
                    self.assertEqual(rubric.returncode, 0, rubric.stderr)
                    for line in case["expected"] + case["forbidden"]:
                        self.assertIn(line, rubric.stdout)
                    refusal = cli(PREPARE, "prepare", case["id"], dest)
                    self.assertEqual(refusal.returncode, 2, refusal.stdout)
                    self.assertEqual(contents(dest), expected)
                    if case["id"] == "refactor-residual":
                        verifier = cli(VERIFY, "--base", dest / "base", "--target", dest / "target", "--recipe", dest / "recipe.json")
                        self.assertEqual(verifier.returncode, 1, verifier.stderr)
                        self.assertIn("content differs: 'core.py'", verifier.stdout)
