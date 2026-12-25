# Auditor CLI

The auditor performs deterministic static inspection of a local checkout. It reads supported governance files, `.github` issue configuration, GitHub Actions YAML, and local Git metadata. It does not contact GitHub, resolve organization policy, inspect live rulesets, or run repository code.

## Command grammar

```text
maintainer-defense audit [TARGET]
  [--format human|summary|json|sarif|html|markdown|badge]
  [--color auto|always|never]
  [--output PATH]
  [--fail-on critical|high|medium|low|note]
  [--baseline REPORT.json | --compare-ref GIT_REF]
  [--config PATH]
  [--new-only]

maintainer-defense fix [TARGET]
  [--output PATH]
  [--safe-only]
  [--dry-run]
  [--verify]

maintainer-defense explain [RULE_ID]
```

`TARGET` defaults to the current directory.

## Audit behavior

- `human` is the default and includes evidence and remediation guidance.
- `summary` emits aggregate counts only.
- `markdown` writes a table of findings (severity, rule link, location, evidence) with remediation in a collapsed section, ready to paste into a pull request comment or `$GITHUB_STEP_SUMMARY`.
- `badge` writes a small SVG badge ("maintainer defense: passing", or the finding count coloured by the worst severity) for a README; commit it with `--output docs/maintainer-defense.svg` and reference it as an image.
- `--color` colours the severity of each `human` finding. `auto` (default) colours only on a terminal without `--output`; `NO_COLOR` turns it off and `FORCE_COLOR` turns it on.
- `html` writes one self-contained page (no scripts or remote assets, a restrictive CSP, light and dark themes) with a tile per severity and one card per finding: evidence, risk, safe remediation and patch availability. The tab title and a shield favicon (inline data URI) show the outcome: "✅ Clean" or "⚠️ N findings" coloured by the worst severity. Use it with `--output audit.html` to share results with people who do not read terminal output.
- `json` conforms to `auditor.schema.json` and preserves fingerprints and locations.
- `sarif` emits SARIF 2.1.0 with stable help links to [Auditor rules](AUDITOR_RULES.md).
- `--output` writes atomically to the chosen local path; otherwise output goes to standard output.
- `--fail-on` returns 2 for a matching effective finding, 1 for a usage or input error, and 0 otherwise.

Severity represents the plausible authority or impact of the detected pattern, not exploitability proof.

## New-finding comparison

Exactly one comparison source is required with `--new-only`:

```bash
maintainer-defense audit . --baseline previous.json --new-only --format json
maintainer-defense audit . --compare-ref origin/main --new-only --fail-on high
```

`--baseline` accepts a schema-v1 JSON report. `--compare-ref` archives and audits a local Git revision in a temporary directory; it does not check out the revision or execute it. A finding is new when its 24-character fingerprint is absent from the comparison.

## pre-commit hook

The repository publishes a [pre-commit](https://pre-commit.com) hook (`.pre-commit-hooks.yaml`). Pin `rev` to a full commit SHA, or to release tag `v1.3.0` or later (earlier tags do not contain the hook file):

```yaml
repos:
  - repo: https://github.com/thangldw/awesome-maintainer-defense
    rev: v1.3.0  # or a full commit SHA
    hooks:
      - id: maintainer-defense-audit
```

The hook runs `maintainer-defense audit --format summary --fail-on high` on the whole checkout (no filenames are passed) and only when a commit touches `.github/`, `SECURITY.md`, `CODEOWNERS` or `.maintainer-defense.json`. Override the threshold with `args`, for example `args: [--fail-on, medium]`; later flags win over the default ones. The hook installs the package from the pinned revision into pre-commit's own environment and audits offline.

## Suppressions

The auditor discovers only `TARGET/.maintainer-defense.json` by default. `--config PATH` selects another file explicitly. Suppressions are applied before comparison and threshold evaluation. Invalid, duplicate, unknown, or unmatched active selectors fail closed. See [Configuration](CONFIGURATION.md).

## Patch generation

`fix` writes a unified diff to standard output or `--output`. It never changes repository files, Git state, GitHub settings, branches, or pull requests. `--safe-only` omits proposals that require contextual review. `--dry-run` is a compatibility flag; all fixes are patch-only.

### Verifying a patch

`fix --verify` still emits the patch as usual, then writes the same proposed file content into a scratch copy of the target (excluding `.git`, `node_modules`, `.venv`), re-runs the audit there, and prints a summary on standard error:

- **resolved**: findings the patch targeted that no longer appear.
- **unresolved**: targeted findings that still appear.
- **introduced**: findings that appear only after the patch.

The command returns 2 when anything is unresolved or introduced, otherwise 0. The target is never modified. This checks the audit result of the patched content, not whether your workflow still behaves correctly: review the diff and run your normal CI before merging.

## Rule explanations

`explain` lists every rule ID with its severity and title. `explain MD-WF-002` (case-insensitive) prints the rule's rationale, safe remediation, help link, and framework mappings from the bundled rule registry. It reads no repository and needs no network.

## Installer compatibility

The same artifact exposes the defense-kit installer:

```bash
maintainer-defense install --target . --profile observe --language en
maintainer-defense install --target . --profile observe --language en --apply
maintainer-defense install --target . --verify
maintainer-defense install --target . --uninstall
```

Preview is the default. Install, verify, and uninstall behavior is documented by the [deployable kit](../kits/maintainer-defense-kit/README.md).
