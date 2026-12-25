#!/usr/bin/env python3
"""Exercise the built artifact referenced by each public quickstart."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_VERSION = "1.4.0"
READMES = ("README.md",)
INSTALL_PAGES = READMES + (
    "docs/GETTING_STARTED.md",
)
AUDIT_COMMAND = re.compile(
    r"^python3\s+(?P<path>\S*maintainer-defense-kit\.py)\s+audit\s+\.$",
    re.MULTILINE,
)
SOURCE_QUICKSTART = re.compile(
    r"^make standalone\npython3\s+(?P<path>\S*maintainer-defense-kit\.py)\s+audit\s+\.$",
    re.MULTILINE,
)


class QuickstartTests(unittest.TestCase):
    def test_public_install_paths_are_pinned_to_release_version(self) -> None:
        expected_pipx = f"pipx install maintainer-defense-kit=={EXPECTED_VERSION}"
        expected_release = f"/releases/download/v{EXPECTED_VERSION}/maintainer-defense-kit.py"
        for filename in INSTALL_PAGES:
            with self.subTest(page=filename):
                text = (ROOT / filename).read_text(encoding="utf-8")
                self.assertIn(expected_pipx, text)
                if filename in {"README.md", "docs/GETTING_STARTED.md"}:
                    self.assertIn(expected_release, text)

    def test_root_locale_audit_commands_use_the_same_artifact(self) -> None:
        paths = {}
        for filename in READMES:
            text = (ROOT / filename).read_text(encoding="utf-8")
            match = AUDIT_COMMAND.search(text)
            self.assertIsNotNone(match, f"{filename} has no source-checkout audit command")
            paths[filename] = match.group("path")
        self.assertEqual(set(paths.values()), {"dist/maintainer-defense-kit.py"})

    def test_documented_built_artifact_exists_and_runs(self) -> None:
        root_readme = (ROOT / "README.md").read_text(encoding="utf-8")
        source_quickstart = SOURCE_QUICKSTART.search(root_readme)
        self.assertIsNotNone(source_quickstart, "README.md has no executable source quickstart")
        subprocess.run(
            ["make", "standalone"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(source_quickstart.group("path"), "dist/maintainer-defense-kit.py")

        for filename in READMES:
            with self.subTest(readme=filename):
                text = (ROOT / filename).read_text(encoding="utf-8")
                match = AUDIT_COMMAND.search(text)
                self.assertIsNotNone(match, f"{filename} has no source-checkout audit command")
                artifact = ROOT / match.group("path")
                self.assertTrue(artifact.is_file(), f"{filename} points to missing {artifact}")
                result = subprocess.run(
                    [sys.executable, str(artifact), "audit", str(ROOT), "--format", "summary"],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("findings", result.stdout)

    def test_validator_rejects_a_missing_public_pilot_form(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory) / "repository"
            shutil.copytree(
                ROOT,
                checkout,
                ignore=shutil.ignore_patterns(".git", ".worktrees", "dist", "generated", "__pycache__"),
            )
            (checkout / ".github/ISSUE_TEMPLATE/auditor-pilot.yml").unlink(missing_ok=True)
            result = subprocess.run(
                [sys.executable, "scripts/validate.py"],
                cwd=checkout,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("auditor-pilot.yml", result.stderr)

    def test_validator_rejects_a_missing_field_report_form(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "repository"
            shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns(".git", ".worktrees", "dist"))
            target.joinpath(".github/ISSUE_TEMPLATE/field-report.yml").unlink()
            result = subprocess.run(
                [sys.executable, str(target / "scripts/validate.py")],
                cwd=target,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("field-report.yml", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
