#!/usr/bin/env python3
"""Corpus, contract, patch, and mutation tests for the repository auditor."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/install_kit.py"
CORPUS = ROOT / "tests/fixtures/auditor/corpus.json"
PIN = "9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
UPLOAD_PIN = "043fb46d1a93c77aae656e7c1c64a875d1fc6a0a"
DOWNLOAD_PIN = "3e5f45b2cfb9172054b4087a40e8e0b5a5461e7c"
VALID_SUPPRESSION = {
    "schema_version": 1,
    "suppressions": [
        {
            "rule_id": "MD-WF-003",
            "path": ".github/workflows/ci.yml",
            "reason": "Migration is tracked in issue 42",
            "owner": "@maintainers",
            "expires_on": "2026-12-31",
        }
    ],
}

spec = importlib.util.spec_from_file_location("maintainer_defense", CLI)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

BASE_FILES = {
    "SECURITY.md": "Report vulnerabilities privately through GitHub Security Advisories.\n",
    ".github/CODEOWNERS": "/.github/ @maintainers\n/SECURITY.md @maintainers\n",
    ".github/ISSUE_TEMPLATE/bug.yml": "name: Bug report\ndescription: Provide reproducible evidence\nbody: []\n",
    ".github/dependabot.yml": "version: 2\nupdates: []\n",
    "docs/OPERATIONS.md": "Branch protection requires review and passing status checks.\n",
    ".github/workflows/ci.yml": f"""name: CI
on: [pull_request]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{PIN}
        with:
          persist-credentials: false
      - run: python -m unittest
""",
}

UNTRUSTED_ARTIFACT_PRODUCER = f"""name: PR Tests
on:
  pull_request:
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: mkdir -p output && printf '#!/bin/sh\\necho report\\n' > output/report.sh
      - uses: actions/upload-artifact@{UPLOAD_PIN}
        with:
          name: pr-output
          path: output
"""

PRIVILEGED_ARTIFACT_CONSUMER = f"""name: Publish
on:
  workflow_run:
    workflows: [\"PR Tests\"]
    types: [completed]
permissions: {{}}
jobs:
  publish:
    permissions:
      contents: write
    runs-on: ubuntu-latest
    steps:
      - uses: actions/download-artifact@{DOWNLOAD_PIN}
        with:
          name: pr-output
          path: downloaded
          github-token: ${{{{ github.token }}}}
          run-id: ${{{{ github.event.workflow_run.id }}}}
      - run: sh downloaded/report.sh
"""


def materialize(target: Path, case: dict) -> None:
    files = dict(BASE_FILES)
    files.update(case.get("files", {}))
    if "workflow" in case:
        files[".github/workflows/ci.yml"] = case["workflow"]
    for relative in case.get("remove", []):
        files.pop(relative, None)
    for relative, content in files.items():
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


class AuditorTests(unittest.TestCase):
    def run_cli(self, *arguments: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI), *(str(value) for value in arguments)],
            text=True,
            capture_output=True,
            check=False,
        )

    def audit_files(self, files: dict[str, str]) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "multi-file", "files": files})
            return module.audit_repository(target)

    def test_labeled_corpus(self) -> None:
        corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(corpus["cases"]), 50)
        for case in corpus["cases"]:
            with self.subTest(case=case["id"]), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp)
                materialize(target, case)
                report = module.audit_repository(target)
                rules = {finding["rule_id"] for finding in report["findings"]}
                self.assertEqual(set(case.get("expected", [])), rules)
                self.assertFalse(set(case.get("absent", [])) & rules, rules)

    def test_json_and_sarif_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "contract"})
            target.joinpath(".github/workflows/ci.yml").write_text(
                BASE_FILES[".github/workflows/ci.yml"].replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(CLI), "audit", str(target), "--format", "json"],
                text=True, capture_output=True, check=True,
            )
            report = json.loads(result.stdout)
            self.assertEqual(report["schema_version"], 1)
            finding = next(item for item in report["findings"] if item["rule_id"] == "MD-WF-003")
            self.assertGreater(finding["location"]["line"], 0)
            self.assertIn("threat_scenario", finding)
            sarif = module.render_sarif(report)
            self.assertEqual(sarif["version"], "2.1.0")
            rule = next(
                item
                for item in sarif["runs"][0]["tool"]["driver"]["rules"]
                if item["id"] == "MD-WF-003"
            )
            self.assertTrue(rule["helpUri"].endswith("AUDITOR_RULES.md#md-wf-003"))
            self.assertEqual(
                rule["shortDescription"]["text"],
                "GitHub Action is not pinned to a full commit SHA",
            )
            self.assertEqual(sarif["runs"][0]["results"][0]["locations"][0]["physicalLocation"]["region"]["startLine"], finding["location"]["line"])

    def test_cli_accepts_repository_path_with_spaces(self) -> None:
        corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
        case = next(item for item in corpus["cases"] if item["id"] == "pwn-request")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "repository with spaces"
            materialize(target, case)

            result = self.run_cli("audit", target, "--format", "json")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["summary"]["total"], 3)
            self.assertEqual(
                {item["rule_id"] for item in report["findings"]},
                {"MD-WF-004", "MD-WF-005", "MD-WF-006"},
            )

    def test_human_output_leads_with_summary_and_guidance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "human-output"})
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                BASE_FILES[".github/workflows/ci.yml"].replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            output = module.render_human(module.audit_repository(target))
            self.assertEqual(output.splitlines()[0], "1 finding · 1 medium")
            self.assertIn("Evidence:", output)
            self.assertIn("Safe remediation:", output)
            self.assertIn("AUDITOR_RULES.md#md-wf-003", output)

    def test_html_output_is_self_contained_and_escaped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "html-output"})
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                BASE_FILES[".github/workflows/ci.yml"].replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            report = module.audit_repository(target)
            report["findings"][0]["message"] = "<script>alert(1)</script>"
            output = module.render_html(report)
            self.assertTrue(output.startswith("<!doctype html>"))
            self.assertNotIn("<script", output)
            self.assertIn("&lt;script&gt;", output)
            self.assertIn("default-src 'none'", output)
            self.assertIn("MD-WF-003", output)
            clean = module.render_html({**report, "findings": [], "summary": {**report["summary"], "total": 0}})
            self.assertIn("No findings", clean)
            self.assertIn("<title>✅ Clean · Maintainer Defense audit</title>", clean)
            self.assertIn("finding", output.split("<title>")[1].split("</title>")[0])
            self.assertIn('<link rel="icon" href="data:image/svg+xml,', output)

    def test_human_color_only_when_asked_or_on_a_terminal(self) -> None:
        text = "1 finding · 1 high\n\nHIGH     MD-WF-007 a.yml:1:1\n  Evidence: x\n"
        colored = module.colorize_human(text)
        self.assertIn("\033[1;31mHIGH\033[0m", colored)
        self.assertTrue(colored.startswith("1 finding"))
        self.assertFalse(module.use_color("never", None))
        self.assertTrue(module.use_color("always", Path("x")))
        os.environ["NO_COLOR"] = "1"
        try:
            self.assertFalse(module.use_color("auto", None))
        finally:
            del os.environ["NO_COLOR"]

    def test_markdown_output_escapes_table_cells(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "markdown-output"})
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(BASE_FILES[".github/workflows/ci.yml"].replace(f"@{PIN}", "@v4"), encoding="utf-8")
            report = module.audit_repository(target)
            report["findings"][0]["message"] = "a | b\nc"
            md = module.render_markdown(report)
            self.assertTrue(md.startswith("## Maintainer Defense audit"))
            self.assertIn("a \\| b c", md)
            self.assertIn("MD-WF-003", md)
            empty = module.render_markdown({**report, "findings": [], "summary": {**report["summary"], "total": 0}})
            self.assertIn("No findings", empty)

    def test_badge_reflects_worst_severity(self) -> None:
        clean = module.render_badge({"findings": []})
        self.assertTrue(clean.startswith("<svg"))
        self.assertIn("passing", clean)
        self.assertIn("#1a7f37", clean)
        rows = [{"severity": "low"}, {"severity": "high"}]
        badge = module.render_badge({"findings": rows})
        self.assertIn("2 findings · high", badge)
        self.assertIn("#cf222e", badge)

    def test_documented_quickstart_artifact_matches_json_contract(self) -> None:
        readme = ROOT.joinpath("README.md").read_text(encoding="utf-8")
        command = re.search(
            r"^python3\s+(\S*maintainer-defense-kit\.py)\s+audit\s+\.$",
            readme,
            re.MULTILINE,
        )
        self.assertIsNotNone(command)
        subprocess.run(
            [sys.executable, "scripts/build_standalone.py"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
        case = next(item for item in corpus["cases"] if item["id"] == "pwn-request")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, case)
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / command.group(1)),
                    "audit",
                    str(target),
                    "--format",
                    "json",
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=True,
            )
        report = json.loads(result.stdout)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["summary"]["total"], 3)
        self.assertEqual(
            {item["rule_id"] for item in report["findings"]},
            {"MD-WF-004", "MD-WF-005", "MD-WF-006"},
        )

    def test_rule_registry_matches_implementation_docs_and_corpus(self) -> None:
        registry = module.rule_catalog()
        implemented = set(
            re.findall(r'"(MD-(?:GOV|WF|MOD)-[0-9]{3})"', CLI.read_text(encoding="utf-8"))
        )
        documented = set(
            re.findall(
                r"^### (MD-(?:GOV|WF|MOD)-[0-9]{3})$",
                ROOT.joinpath("docs/AUDITOR_RULES.md").read_text(encoding="utf-8"),
                re.MULTILINE,
            )
        )
        corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
        expected = {
            rule_id
            for case in corpus["cases"]
            for rule_id in case.get("expected", []) + case.get("absent", [])
        }
        self.assertEqual(set(registry), implemented)
        self.assertEqual(set(registry), documented)
        self.assertEqual(set(registry), expected)

    def test_fix_emits_patch_without_modifying_repository(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "fix", "workflow": "name: triage\non: [issues]\njobs:\n  triage:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: owner/moderator@0123456789abcdef0123456789abcdef01234567\n        with:\n          close-pr: true\n          min-account-age: 30\n"})
            workflow = target / ".github/workflows/ci.yml"
            before = workflow.read_bytes()
            result = subprocess.run(
                [sys.executable, str(CLI), "fix", str(target), "--dry-run"],
                text=True, capture_output=True, check=True,
            )
            self.assertEqual(workflow.read_bytes(), before)
            self.assertIn("permissions: {}", result.stdout)
            self.assertIn("close-pr: false", result.stdout)
            self.assertIn("min-account-age: 0", result.stdout)

    def test_fix_verify_confirms_patch_on_scratch_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "verify", "workflow": "name: triage\non: [issues]\npermissions: write-all\njobs:\n  triage:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: owner/moderator@0123456789abcdef0123456789abcdef01234567\n        with:\n          close-pr: true\n"})
            workflow = target / ".github/workflows/ci.yml"
            before = workflow.read_bytes()
            result = subprocess.run(
                [sys.executable, str(CLI), "fix", str(target), "--verify"],
                text=True, capture_output=True, check=True,
            )
            self.assertEqual(workflow.read_bytes(), before)
            self.assertIn("permissions: {}", result.stdout)
            self.assertIn("0 unresolved, 0 introduced", result.stderr)
            self.assertIn("target was not modified", result.stderr)

    def test_fix_verify_with_no_patches_is_a_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "verify-noop"})
            report = module.audit_repository(target)
            result = module.verify_patches(report, safe_only=False)
            self.assertEqual(result["patched_files"], 0)
            self.assertIn("no applicable patches", module.render_verification(result))

    def test_verify_patches_flags_unresolved_and_introduced_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "verify-fail", "workflow": "name: triage\non: [issues]\npermissions: write-all\njobs:\n  triage:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: owner/moderator@0123456789abcdef0123456789abcdef01234567\n"})
            report = module.audit_repository(target)
            fixable = next(item for item in report["findings"] if item["fix"]["available"])
            # A re-audit that still reports the targeted finding plus a new one.
            introduced = dict(fixable, fingerprint="f" * 24, message="synthetic regression")
            rerun = module.report_with_findings(report, [fixable, introduced])
            with mock.patch.object(module, "audit_repository", return_value=rerun):
                result = module.verify_patches(report, safe_only=False)
            self.assertEqual([item["rule_id"] for item in result["unresolved"]], [fixable["rule_id"]])
            self.assertEqual([item["message"] for item in result["introduced"]], ["synthetic regression"])
            rendered = module.render_verification(result)
            self.assertIn("UNRESOLVED", rendered)
            self.assertIn("INTRODUCED", rendered)
            with mock.patch.object(module, "verify_patches", return_value=result), \
                    self.assertRaises(SystemExit) as raised:
                module.run_auditor("fix", [str(target), "--verify", "--output", str(target / "p.patch")])
            self.assertEqual(raised.exception.code, 2)

    def test_explain_lists_registry_and_describes_one_rule(self) -> None:
        listing = subprocess.run(
            [sys.executable, str(CLI), "explain"], text=True, capture_output=True, check=True,
        ).stdout
        registry = json.loads((ROOT / "auditor-rules.json").read_text(encoding="utf-8"))["rules"]
        self.assertEqual({line.split()[0] for line in listing.splitlines()}, {item["id"] for item in registry})
        detail = subprocess.run(
            [sys.executable, str(CLI), "explain", "md-wf-002"], text=True, capture_output=True, check=True,
        ).stdout
        self.assertIn("MD-WF-002 · HIGH", detail)
        self.assertIn("Safe remediation:", detail)
        unknown = subprocess.run(
            [sys.executable, str(CLI), "explain", "MD-XX-999"], text=True, capture_output=True,
        )
        self.assertEqual(unknown.returncode, 1)
        self.assertIn("unknown rule ID", unknown.stderr)

    def test_fingerprint_survives_unrelated_line_shift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "fingerprint"})
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                BASE_FILES[".github/workflows/ci.yml"].replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            before = next(
                item for item in module.audit_repository(target)["findings"]
                if item["rule_id"] == "MD-WF-003"
            )
            workflow.write_text("# unrelated comment\n" + workflow.read_text(encoding="utf-8"), encoding="utf-8")
            after = next(
                item for item in module.audit_repository(target)["findings"]
                if item["rule_id"] == "MD-WF-003"
            )
            self.assertNotEqual(before["location"]["line"], after["location"]["line"])
            self.assertEqual(before["fingerprint"], after["fingerprint"])

    def test_permission_and_pin_mutations_are_killed(self) -> None:
        mutations = {
            "remove-permissions": lambda value: value.replace("permissions:\n  contents: read\n", ""),
            "grant-write-all": lambda value: value.replace("permissions:\n  contents: read", "permissions: write-all"),
            "unpin-action": lambda value: value.replace(PIN, "v4"),
            "enable-persisted-token": lambda value: value.replace("contents: read", "contents: write").replace("        with:\n          persist-credentials: false\n", ""),
        }
        expected = {
            "remove-permissions": "MD-WF-001",
            "grant-write-all": "MD-WF-002",
            "unpin-action": "MD-WF-003",
            "enable-persisted-token": "MD-WF-006",
        }
        for name, mutate in mutations.items():
            with self.subTest(mutation=name), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp)
                materialize(target, {"id": name})
                workflow = target / ".github/workflows/ci.yml"
                workflow.write_text(mutate(workflow.read_text(encoding="utf-8")), encoding="utf-8")
                rules = {item["rule_id"] for item in module.audit_repository(target)["findings"]}
                self.assertIn(expected[name], rules)

    def test_all_write_scopes_count_as_job_authority(self) -> None:
        write_scopes = (
            "actions",
            "artifact-metadata",
            "attestations",
            "checks",
            "code-quality",
            "contents",
            "deployments",
            "discussions",
            "id-token",
            "issues",
            "packages",
            "pages",
            "pull-requests",
            "security-events",
            "statuses",
        )
        for scope in write_scopes:
            with self.subTest(scope=scope), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp)
                materialize(
                    target,
                    {
                        "id": scope,
                        "workflow": f"""name: dangerous
on:
  pull_request_target:
permissions: {{}}
jobs:
  publish:
    permissions:
      {scope}: write
    runs-on: ubuntu-latest
    steps:
      - run: git fetch origin refs/pull/1/head && ./publish.sh
""",
                    },
                )
                rules = {item["rule_id"] for item in module.audit_repository(target)["findings"]}
                self.assertIn("MD-WF-005", rules)

    def test_privileged_trigger_is_found_in_every_yaml_form(self) -> None:
        body = """
permissions: {}
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: npm test
        env:
          TOKEN: ${{ secrets.TOKEN }}
"""
        forms = (
            "on: pull_request_target",
            "on: pull_request_target # reviewed",
            "'on': pull_request_target",
            '"on": [push, "pull_request_target"]',
            "on: [\n  push,\n  pull_request_target\n]",
            "on: {pull_request_target: {types: [opened, synchronize]}}",
            "on:\n  - push\n  - pull_request_target",
            "on:\n- pull_request_target",
            "on: # events\n  pull_request_target:",
            "on:\n    pull_request_target:\n        types: [opened]",
        )
        for form in forms:
            with self.subTest(form=form):
                report = self.audit_files({".github/workflows/test.yml": f"name: t\n{form}{body}"})
                rules = {item["rule_id"] for item in report["findings"]}
                self.assertLessEqual({"MD-WF-004", "MD-WF-005"}, rules)

        safe_forms = (
            "on: pull_request",
            "on: [push, pull_request]  # not pull_request_target",
            "on:\n  pull_request:\n    branches: [pull_request_target]",
            "on: {push: {branches: [pull_request_target]}}",
        )
        for form in safe_forms:
            with self.subTest(form=form):
                report = self.audit_files({".github/workflows/test.yml": f"name: t\n{form}{body}"})
                rules = {item["rule_id"] for item in report["findings"]}
                self.assertFalse({"MD-WF-004", "MD-WF-005"} & rules)

    def test_untrusted_job_does_not_borrow_unrelated_job_authority(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(
                target,
                {
                    "id": "separate-authority",
                    "workflow": """name: separated
on:
  pull_request_target:
permissions: {}
jobs:
  inspect:
    permissions:
      contents: read
    runs-on: ubuntu-latest
    steps:
      - run: git fetch origin refs/pull/1/head && ./inspect.sh
  publish:
    permissions:
      checks: write
    runs-on: ubuntu-latest
    steps:
      - run: echo publish trusted metadata
""",
                },
            )
            rules = {item["rule_id"] for item in module.audit_repository(target)["findings"]}
            self.assertNotIn("MD-WF-005", rules)

    def test_untrusted_artifact_to_privileged_workflow(self) -> None:
        report = self.audit_files(
            {
                ".github/workflows/test.yml": UNTRUSTED_ARTIFACT_PRODUCER,
                ".github/workflows/publish.yml": PRIVILEGED_ARTIFACT_CONSUMER,
            }
        )
        findings = [item for item in report["findings"] if item["rule_id"] == "MD-WF-008"]
        self.assertEqual(len(findings), 1)
        self.assertIn(".github/workflows/test.yml", findings[0]["threat_scenario"])
        self.assertIn(".github/workflows/publish.yml", findings[0]["threat_scenario"])

    def test_artifact_trust_path_requires_execution_and_authority(self) -> None:
        download_only = PRIVILEGED_ARTIFACT_CONSUMER.replace(
            "      - run: sh downloaded/report.sh\n", "      - run: sha256sum downloaded/report.sh\n"
        )
        no_authority = PRIVILEGED_ARTIFACT_CONSUMER.replace(
            "    permissions:\n      contents: write\n", "    permissions: {}\n"
        )
        for name, consumer in (("download-only", download_only), ("no-authority", no_authority)):
            with self.subTest(case=name):
                report = self.audit_files(
                    {
                        ".github/workflows/test.yml": UNTRUSTED_ARTIFACT_PRODUCER,
                        ".github/workflows/publish.yml": consumer,
                    }
                )
                rules = {item["rule_id"] for item in report["findings"]}
                self.assertNotIn("MD-WF-008", rules)

    def test_artifact_trust_path_requires_matching_downloaded_content(self) -> None:
        cases = (
            ("shell", "sh downloaded/report.sh", "downloaded", True),
            ("source", "source ./downloaded/env.sh", "downloaded", True),
            ("dot-source", ". downloaded/env.sh", "downloaded", True),
            ("direct", "./downloaded/tool", "downloaded", True),
            ("relative-direct", "downloaded/tool", "downloaded", True),
            ("top-level-python", "python downloaded.py", ".", True),
            ("unrelated-script", "sh scripts/trusted-release.sh", "downloaded", False),
        )
        for name, command, destination, expected in cases:
            with self.subTest(case=name):
                consumer = PRIVILEGED_ARTIFACT_CONSUMER.replace(
                    "path: downloaded", f"path: {destination}"
                ).replace("sh downloaded/report.sh", command)
                report = self.audit_files(
                    {
                        ".github/workflows/test.yml": UNTRUSTED_ARTIFACT_PRODUCER,
                        ".github/workflows/publish.yml": consumer,
                    }
                )
                rules = {item["rule_id"] for item in report["findings"]}
                self.assertEqual("MD-WF-008" in rules, expected)

    def test_artifact_trust_path_detects_downloaded_local_action(self) -> None:
        consumer = PRIVILEGED_ARTIFACT_CONSUMER.replace(
            "      - run: sh downloaded/report.sh\n",
            "      - uses: ./downloaded/action\n",
        )
        report = self.audit_files(
            {
                ".github/workflows/test.yml": UNTRUSTED_ARTIFACT_PRODUCER,
                ".github/workflows/publish.yml": consumer,
            }
        )
        rules = {item["rule_id"] for item in report["findings"]}
        self.assertIn("MD-WF-008", rules)

    def test_artifact_trust_path_ignores_commented_local_action(self) -> None:
        consumer = PRIVILEGED_ARTIFACT_CONSUMER.replace(
            "      - run: sh downloaded/report.sh\n",
            "      # - uses: ./downloaded/action\n"
            "      - run: sh scripts/trusted-release.sh\n",
        )
        report = self.audit_files(
            {
                ".github/workflows/test.yml": UNTRUSTED_ARTIFACT_PRODUCER,
                ".github/workflows/publish.yml": consumer,
            }
        )
        rules = {item["rule_id"] for item in report["findings"]}
        self.assertNotIn("MD-WF-008", rules)

    def test_artifact_trust_path_requires_remote_run_and_matching_name(self) -> None:
        missing_run = PRIVILEGED_ARTIFACT_CONSUMER.replace(
            "          run-id: ${{ github.event.workflow_run.id }}\n", ""
        )
        wrong_name = PRIVILEGED_ARTIFACT_CONSUMER.replace("name: pr-output", "name: other")
        for name, consumer in (("missing-run", missing_run), ("wrong-name", wrong_name)):
            with self.subTest(case=name):
                report = self.audit_files(
                    {
                        ".github/workflows/test.yml": UNTRUSTED_ARTIFACT_PRODUCER,
                        ".github/workflows/publish.yml": consumer,
                    }
                )
                rules = {item["rule_id"] for item in report["findings"]}
                self.assertNotIn("MD-WF-008", rules)

    def test_new_only_accepts_one_baseline_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "baseline", "remove": ["SECURITY.md"]})
            baseline_path = target / "baseline.json"
            baseline_path.write_text(
                json.dumps(module.audit_repository(target)), encoding="utf-8"
            )
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                workflow.read_text(encoding="utf-8").replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            result = self.run_cli(
                "audit", target, "--baseline", baseline_path, "--new-only", "--format", "json"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual([item["rule_id"] for item in report["findings"]], ["MD-WF-003"])
            self.assertEqual(report["summary"]["total"], 1)

    def test_new_only_rejects_invalid_comparison_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "comparison-errors"})
            malformed = target / "malformed.json"
            malformed.write_text('{"schema_version": 2, "findings": []}', encoding="utf-8")
            cases = (
                ("missing", ("audit", target, "--new-only"), 1),
                (
                    "both",
                    (
                        "audit", target, "--new-only", "--baseline", malformed,
                        "--compare-ref", "HEAD",
                    ),
                    1,
                ),
                (
                    "malformed",
                    ("audit", target, "--new-only", "--baseline", malformed),
                    1,
                ),
                (
                    "unknown-ref",
                    ("audit", target, "--new-only", "--compare-ref", "not-a-ref"),
                    1,
                ),
            )
            for name, arguments, expected_code in cases:
                with self.subTest(case=name):
                    result = self.run_cli(*arguments)
                    self.assertEqual(result.returncode, expected_code, result.stderr)

    def test_output_write_is_atomic_on_replace_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            output.write_text("original\n", encoding="utf-8")
            with mock.patch.object(module.os, "replace", side_effect=OSError("simulated")):
                with self.assertRaises(OSError):
                    module.emit_output("replacement\n", output)
            self.assertEqual(output.read_text(encoding="utf-8"), "original\n")
            self.assertEqual(list(output.parent.glob(f".{output.name}.*")), [])

    def test_compare_ref_reports_only_findings_added_after_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "git-delta"})
            subprocess.run(["git", "init", "-q"], cwd=target, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=target, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=target, check=True)
            subprocess.run(["git", "add", "."], cwd=target, check=True)
            subprocess.run(["git", "commit", "-qm", "safe baseline"], cwd=target, check=True)
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                workflow.read_text(encoding="utf-8").replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=target, check=True)
            subprocess.run(["git", "commit", "-qm", "introduce finding"], cwd=target, check=True)
            result = self.run_cli(
                "audit", target, "--compare-ref", "HEAD^", "--new-only", "--format", "json"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual([item["rule_id"] for item in report["findings"]], ["MD-WF-003"])

    def test_valid_path_and_fingerprint_suppressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "suppression"})
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                workflow.read_text(encoding="utf-8").replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            report = module.audit_repository(target)
            finding = next(item for item in report["findings"] if item["rule_id"] == "MD-WF-003")
            path_config = target / "path.json"
            path_config.write_text(json.dumps(VALID_SUPPRESSION), encoding="utf-8")
            entries = module.load_suppressions(path_config, date(2026, 8, 23))
            effective, count, warnings = module.apply_suppressions(report, entries)
            self.assertEqual((count, warnings, effective["summary"]["total"]), (1, [], 0))

            fingerprint_config = target / "fingerprint.json"
            payload = json.loads(json.dumps(VALID_SUPPRESSION))
            payload["suppressions"][0].pop("path")
            payload["suppressions"][0]["fingerprint"] = finding["fingerprint"]
            fingerprint_config.write_text(json.dumps(payload), encoding="utf-8")
            entries = module.load_suppressions(fingerprint_config, date(2026, 8, 23))
            _, count, _ = module.apply_suppressions(report, entries)
            self.assertEqual(count, 1)

    def test_suppression_validation_is_fail_closed(self) -> None:
        mutations = {
            "unknown-rule": lambda item: item.update(rule_id="MD-WF-999"),
            "empty-reason": lambda item: item.update(reason="  "),
            "empty-owner": lambda item: item.update(owner=""),
            "invalid-date": lambda item: item.update(expires_on="2026-02-30"),
            "no-selector": lambda item: item.pop("path"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, mutate in mutations.items():
                with self.subTest(case=name):
                    payload = json.loads(json.dumps(VALID_SUPPRESSION))
                    mutate(payload["suppressions"][0])
                    path = root / f"{name}.json"
                    path.write_text(json.dumps(payload), encoding="utf-8")
                    with self.assertRaises(module.KitError):
                        module.load_suppressions(path, date(2026, 8, 23))

            duplicate = json.loads(json.dumps(VALID_SUPPRESSION))
            duplicate["suppressions"].append(dict(duplicate["suppressions"][0]))
            duplicate_path = root / "duplicate.json"
            duplicate_path.write_text(json.dumps(duplicate), encoding="utf-8")
            with self.assertRaises(module.KitError):
                module.load_suppressions(duplicate_path, date(2026, 8, 23))

    def test_expired_and_unmatched_suppressions_do_not_hide_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "expired-suppression"})
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                workflow.read_text(encoding="utf-8").replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            report = module.audit_repository(target)
            expired = json.loads(json.dumps(VALID_SUPPRESSION))
            expired["suppressions"][0]["expires_on"] = "2026-08-22"
            expired_path = target / "expired.json"
            expired_path.write_text(json.dumps(expired), encoding="utf-8")
            entries = module.load_suppressions(expired_path, date(2026, 8, 23))
            effective, count, warnings = module.apply_suppressions(report, entries)
            self.assertEqual(count, 0)
            self.assertEqual(effective["summary"]["total"], report["summary"]["total"])
            self.assertTrue(any("expired" in warning.lower() for warning in warnings))

            unmatched = json.loads(json.dumps(VALID_SUPPRESSION))
            unmatched["suppressions"][0]["path"] = ".github/workflows/other.yml"
            unmatched_path = target / "unmatched.json"
            unmatched_path.write_text(json.dumps(unmatched), encoding="utf-8")
            entries = module.load_suppressions(unmatched_path, date(2026, 8, 23))
            with self.assertRaises(module.KitError):
                module.apply_suppressions(report, entries)

    def test_default_config_and_standalone_apply_identical_suppressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "standalone-suppression"})
            workflow = target / ".github/workflows/ci.yml"
            workflow.write_text(
                workflow.read_text(encoding="utf-8").replace(f"@{PIN}", "@v4"),
                encoding="utf-8",
            )
            target.joinpath(".maintainer-defense.json").write_text(
                json.dumps(VALID_SUPPRESSION), encoding="utf-8"
            )
            subprocess.run([sys.executable, str(ROOT / "scripts/build_standalone.py")], check=True)
            arguments = ("audit", target, "--format", "json", "--fail-on", "note")
            source = self.run_cli(*arguments)
            standalone = subprocess.run(
                [sys.executable, str(ROOT / "dist/maintainer-defense-kit.py"), *(str(v) for v in arguments)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(source.returncode, 0, source.stderr)
            self.assertEqual(standalone.returncode, 0, standalone.stderr)
            self.assertEqual(json.loads(source.stdout), json.loads(standalone.stdout))
            self.assertIn("suppressed 1 finding", source.stderr.lower())

    def test_fail_on_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            materialize(target, {"id": "threshold"})
            target.joinpath(".github/workflows/ci.yml").write_text("name: bad\non: [push]\npermissions: write-all\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(CLI), "audit", str(target), "--fail-on", "high"],
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
