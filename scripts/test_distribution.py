#!/usr/bin/env python3
"""Verify release versions, artifacts, metadata, and clean installation."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
EXPECTED_VERSION = "1.4.3"


class DistributionTests(unittest.TestCase):
    def test_all_public_versions_match(self) -> None:
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        project = pyproject.split("[project]", 1)[1].split("\n[", 1)[0]
        version = re.search(r'^version = "([^"]+)"$', project, re.MULTILINE)
        self.assertIsNotNone(version)
        self.assertEqual(version.group(1), EXPECTED_VERSION)
        source = (ROOT / "scripts/install_kit.py").read_text(encoding="utf-8")
        self.assertEqual(
            set(re.findall(r'^(?:KIT|AUDITOR)_VERSION = "([^"]+)"', source, re.MULTILINE)),
            {EXPECTED_VERSION},
        )
        plugin_versions = {
            json.loads(path.read_text(encoding="utf-8"))["version"]
            for path in (
                ROOT / ".codex-plugin/plugin.json",
                ROOT / ".claude-plugin/plugin.json",
                ROOT / ".kimi-plugin/plugin.json",
            )
        }
        compat = (ROOT / "compat/maintainer-defense-kit/pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'\nversion = "{EXPECTED_VERSION}"\n', compat)
        self.assertEqual(plugin_versions, {EXPECTED_VERSION})

    def test_standalone_assets_and_formula(self) -> None:
        for name in ("maintainer-defense-kit.py", "maintainer-defense.py"):
            artifact = DIST / name
            checksum_path = DIST / f"{name}.sha256"
            self.assertTrue(artifact.is_file(), f"missing {artifact}; run make package")
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            self.assertEqual(checksum_path.read_text(encoding="ascii"), f"{digest}  {name}\n")
        standalone = DIST / "maintainer-defense-kit.py"
        embedded_payloads = re.findall(
            r"^    '[^']+': '([^']+)',?$",
            standalone.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        self.assertTrue(embedded_payloads)
        self.assertTrue(all(base64.b64decode(payload)[9] == 255 for payload in embedded_payloads))
        digest = hashlib.sha256(standalone.read_bytes()).hexdigest()
        formula = (ROOT / "Formula/maintainer-defense-kit.rb").read_text(encoding="utf-8")
        self.assertIn(f"/v{EXPECTED_VERSION}/maintainer-defense-kit.py\"", formula)
        self.assertIn(f'  sha256 "{digest}"', formula)
        self.assertIn(f"auditor {EXPECTED_VERSION}; kit {EXPECTED_VERSION}", formula)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "repository"
            target.mkdir()
            version = subprocess.run(
                [sys.executable, str(standalone), "--version"],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(
                version.stdout.strip(),
                f"maintainer-defense auditor {EXPECTED_VERSION}; kit {EXPECTED_VERSION}",
            )
            audit = subprocess.run(
                [sys.executable, str(standalone), "audit", str(target), "--format", "json"],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(json.loads(audit.stdout)["schema_version"], 1)

    def test_wheel_and_sdist_contracts(self) -> None:
        wheel_name = f"maintainer_desk-{EXPECTED_VERSION}-py3-none-any.whl"
        sdist_name = f"maintainer_desk-{EXPECTED_VERSION}.tar.gz"
        wheel = DIST / wheel_name
        sdist = DIST / sdist_name
        self.assertTrue(wheel.is_file(), f"missing {wheel_name}; run make package")
        self.assertTrue(sdist.is_file(), f"missing {sdist_name}; run make package")
        with zipfile.ZipFile(wheel) as archive:
            names = set(archive.namelist())
            dist_info = f"maintainer_desk-{EXPECTED_VERSION}.dist-info"
            required = {
                "maintainer_desk.py",
                f"{dist_info}/entry_points.txt",
                f"{dist_info}/METADATA",
            }
            self.assertFalse(required - names)
            entries = archive.read(f"{dist_info}/entry_points.txt").decode("utf-8")
            self.assertIn("maintainer-defense = maintainer_desk:main", entries)
            metadata = archive.read(f"{dist_info}/METADATA").decode("utf-8")
            self.assertIn(f"Version: {EXPECTED_VERSION}", metadata)
        with tarfile.open(sdist, "r:gz") as archive:
            prefix = f"maintainer_desk-{EXPECTED_VERSION}/"
            names = set(archive.getnames())
            required = {
                f"{prefix}pyproject.toml",
                f"{prefix}build_backend.py",
                f"{prefix}generated/maintainer_desk.py",
                f"{prefix}maintainer-defense-config.schema.json",
            }
            self.assertFalse(required - names)

    def test_clean_wheel_install_smoke(self) -> None:
        wheel = DIST / f"maintainer_desk-{EXPECTED_VERSION}-py3-none-any.whl"
        self.assertTrue(wheel.is_file(), f"missing {wheel}; run make package")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            environment = root / "venv"
            subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
            python = environment / "bin/python"
            executable = environment / "bin/maintainer-defense"
            subprocess.run(
                [str(python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)],
                text=True,
                capture_output=True,
                check=True,
            )
            version = subprocess.run(
                [str(executable), "--version"], text=True, capture_output=True, check=True
            )
            self.assertEqual(
                version.stdout.strip(),
                f"maintainer-defense auditor {EXPECTED_VERSION}; kit {EXPECTED_VERSION}",
            )
            target = root / "repository"
            target.mkdir()
            audit = subprocess.run(
                [str(executable), "audit", str(target), "--format", "json"],
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(json.loads(audit.stdout)["schema_version"], 1)

    def test_clean_sdist_install_smoke(self) -> None:
        sdist = DIST / f"maintainer_desk-{EXPECTED_VERSION}.tar.gz"
        self.assertTrue(sdist.is_file(), f"missing {sdist}; run make package")
        with tempfile.TemporaryDirectory() as tmp:
            environment = Path(tmp) / "venv"
            subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
            python = environment / "bin/python"
            executable = environment / "bin/maintainer-defense"
            subprocess.run(
                [str(python), "-m", "pip", "install", "--no-deps", str(sdist)],
                text=True,
                capture_output=True,
                check=True,
            )
            version = subprocess.run(
                [str(executable), "--version"], text=True, capture_output=True, check=True
            )
            self.assertEqual(
                version.stdout.strip(),
                f"maintainer-defense auditor {EXPECTED_VERSION}; kit {EXPECTED_VERSION}",
            )

    def test_old_package_name_upgrades_to_the_new_one(self) -> None:
        """Install a stand-in for 1.4.1 that owns the shared files, then upgrade it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "old"
            old.mkdir()
            (old / "maintainer_defense_kit.py").write_text("def main():\n    print('old')\n", encoding="utf-8")
            (old / "pyproject.toml").write_text(
                '[build-system]\nrequires = ["setuptools>=77.0.3,<82"]\nbuild-backend = "setuptools.build_meta"\n'
                '[project]\nname = "maintainer-defense-kit"\nversion = "1.4.1"\n'
                '[project.scripts]\nmaintainer-defense = "maintainer_defense_kit:main"\n'
                '[tool.setuptools]\npy-modules = ["maintainer_defense_kit"]\n', encoding="utf-8")
            environment = root / "venv"
            subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
            pip = [str(environment / "bin/python"), "-m", "pip", "install", "-q"]
            subprocess.run([*pip, str(old)], check=True, capture_output=True)
            subprocess.run([*pip, "--upgrade", "--no-index", "--find-links", str(DIST),
                            f"maintainer-defense-kit=={EXPECTED_VERSION}"], check=True, capture_output=True)
            expected = f"maintainer-defense auditor {EXPECTED_VERSION}; kit {EXPECTED_VERSION}"
            for command in (
                [str(environment / "bin/maintainer-defense")],
                [str(environment / "bin/maintainer-desk")],
                [str(environment / "bin/python"), "-m", "maintainer_defense_kit"],
            ):
                result = subprocess.run([*command, "--version"], text=True, capture_output=True, check=True)
                self.assertEqual(result.stdout.strip(), expected)
            imported = subprocess.run(
                [str(environment / "bin/python"), "-c",
                 "import maintainer_defense_kit as k; print(k.KIT_VERSION)"],
                text=True, capture_output=True, check=True)
            self.assertEqual(imported.stdout.strip(), EXPECTED_VERSION)


if __name__ == "__main__":
    unittest.main(verbosity=2)
