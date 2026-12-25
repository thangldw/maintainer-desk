# Awesome Maintainer Defense

Offline, read-only auditor for repository governance and GitHub Actions risk, plus a kit of reversible maintainer controls. Python package `maintainer-defense-kit`, latest release [v1.3.0](https://github.com/thangldw/awesome-maintainer-defense/releases/tag/v1.3.0).

The auditor reads local files only: no token, no network request, no execution of repository code. It does not check live GitHub settings and does not judge who wrote a contribution. A finding is a review lead, not proof of compromise or bad intent.

## Quickstart

Python 3.10 or newer. From a source checkout:

```bash
make standalone
python3 dist/maintainer-defense-kit.py audit .
```

Each finding has evidence, a severity and a stable rule ID. Output formats: `--format human|summary|json|sarif|html|markdown|badge`. `--baseline previous.json --new-only` shows only new findings. Details: [Auditor CLI](docs/AUDITOR.md).

## Install

```bash
pipx install maintainer-defense-kit==1.3.0
maintainer-defense audit .
```

Or download the standalone script and check its checksum:

```bash
curl -fLO https://github.com/thangldw/awesome-maintainer-defense/releases/download/v1.3.0/maintainer-defense-kit.py
curl -fLO https://github.com/thangldw/awesome-maintainer-defense/releases/download/v1.3.0/maintainer-defense-kit.py.sha256
shasum -a 256 -c maintainer-defense-kit.py.sha256
python3 maintainer-defense-kit.py audit .
```

A `maintainer-defense-audit` [pre-commit hook](docs/AUDITOR.md#pre-commit-hook), a Homebrew formula (`Formula/`) and an agent skill with Claude Code and Codex plugin manifests (`skills/audit-repository-workflows`) are also available. In Claude Code, install the plugin with `/plugin install awesome-maintainer-defense@anthropic-plugin-directory`; the directory version can trail the latest release. Channels and recovery: [Distribution](docs/DISTRIBUTION.md).

## What it checks

- Missing security policy, code owners, issue forms, dependency updates and branch-policy evidence.
- Workflow risk: broad token permissions, mutable Action references, privileged runs on pull-request input, shell interpolation, unsafe artifacts between workflows.
- Moderation risk: destructive automation, identity or history proxies, missing appeal paths.

Rules and review requirements: [Auditor rules](docs/AUDITOR_RULES.md).

## From finding to patch

`fix` writes a unified diff and never edits the target:

```bash
python3 dist/maintainer-defense-kit.py fix . --output recommended.patch
git apply --check recommended.patch
```

Review the patch in context and apply it through the repository's normal review process. See the [audit-to-action diagram](docs/diagrams/audit-to-action.html).

## Scope of the evidence

Tests cover deterministic detection, JSON/SARIF output, patch-only remediation, installer conflict handling and the shipped workflow invariants. The project makes no claim about field accuracy, live settings coverage, compliance, or authorship. See [Kit assurance](docs/KIT_ASSURANCE.md) and [Threat model](docs/THREAT_MODEL.md).

## Repository layout

| Path | Contents |
| --- | --- |
| `scripts/` | Auditor, renderers, build and test scripts |
| `kits/` | Installable governance kits (balanced, workflow hardening) |
| `policies/`, `responses/` | Policy and reply templates (EN, VI, JA) |
| `catalog.json`, `audits.json` | Curated resource catalog and its audit data, rendered to [docs/CATALOG.md](docs/CATALOG.md) |
| `pilots/` | Recorded pilot runs and fixtures |
| `docs/` | Guides; start with the [documentation map](docs/README.md) |

## Development

```bash
make test          # documentation, auditor, kit, quickstart and pilot tests
make validate      # schema and catalog validation
make standalone    # build dist/maintainer-defense-kit.py
```

## Contributing and support

Read [Contributing](CONTRIBUTING.md) before proposing a rule or catalog entry. Public requests: [Support](SUPPORT.md). Vulnerabilities: [Security](SECURITY.md).

## License

[Apache License 2.0](LICENSE). See [NOTICE](NOTICE).
