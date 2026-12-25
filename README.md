# Maintainer Desk

Triage open issues and pull requests, and audit repository risk, without handing over control of your repository. Formerly Awesome Maintainer Defense; the plugin ID and existing CLI names are unchanged.

| Skill | What you get | Access |
| --- | --- | --- |
| **Triage contributions** | A short queue of open issues and pull requests, with evidence and draft replies | Reads GitHub through your own `gh` sign-in; never posts |
| **Audit repository workflows** | Governance and GitHub Actions findings, with fixes as a reviewable patch | Local files only; no network request |

You decide and send everything. Neither skill scores contributors or guesses whether AI wrote something. A result is a review lead, not proof of compromise or bad intent.

## Get it

| Where | Link |
| --- | --- |
| ChatGPT and Codex | [Maintainer Desk in the plugin directory](https://chatgpt.com/plugins/plugins_6a6edab2886c81918be9c9772e4ca904) |
| Claude | [Claude plugin directory](https://claude.com/plugins): search for `awesome-maintainer-defense`, still listed as Awesome Maintainer Defense |
| PyPI (auditor only) | [`maintainer-defense-kit`](https://pypi.org/project/maintainer-defense-kit/) |
| GitHub | [Latest release](https://github.com/thangldw/maintainer-desk/releases/latest) |

## Use the plugin

In Claude Code:

```text
/plugin install awesome-maintainer-defense@anthropic-plugin-directory
```

Then ask:

- "Triage the open issues and pull requests in OWNER/REPO." In Codex, name the skill: "Use $triage-github-issues-and-prs to triage OWNER/REPO." Codex may not pick it on its own.
- "Find duplicate or incomplete issues and draft replies."
- "Audit this repository's GitHub Actions trust boundaries."

The directory version can trail the latest release. Triage needs the [GitHub CLI](https://cli.github.com) and Python 3.10 or newer. Issue and pull-request text is processed by the AI service you are using; see [Privacy](PRIVACY.md). Contributors can hide instructions for AI agents in that text, so use a read-only GitHub token; see the [Threat model](docs/THREAT_MODEL.md).

## Auditor command line

The auditor also runs without an AI agent. It reads local files only: no token, no network request, no execution of repository code. It does not check live GitHub settings. Python package `maintainer-desk` (formerly `maintainer-defense-kit`), version 1.4.2.

### Quickstart

Python 3.10 or newer. From a source checkout:

```bash
make standalone
python3 dist/maintainer-defense-kit.py audit .
```

Each finding has evidence, a severity and a stable rule ID. Output formats: `--format human|summary|json|sarif|html|markdown|badge`. `--baseline previous.json --new-only` shows only new findings. Details: [Auditor CLI](docs/AUDITOR.md).

### Install

```bash
pipx install maintainer-desk==1.4.2
maintainer-defense audit .
```

Or download the standalone script and check its checksum:

```bash
curl -fLO https://github.com/thangldw/maintainer-desk/releases/download/v1.4.2/maintainer-defense-kit.py
curl -fLO https://github.com/thangldw/maintainer-desk/releases/download/v1.4.2/maintainer-defense-kit.py.sha256
shasum -a 256 -c maintainer-defense-kit.py.sha256
python3 maintainer-defense-kit.py audit .
```

A `maintainer-defense-audit` [pre-commit hook](docs/AUDITOR.md#pre-commit-hook) and a Homebrew formula (`Formula/`) are also available. Channels and recovery: [Distribution](docs/DISTRIBUTION.md).

### What it checks

- Missing security policy, code owners, issue forms, dependency updates and branch-policy evidence.
- Workflow risk: broad token permissions, mutable Action references, privileged runs on pull-request input, shell interpolation, unsafe artifacts between workflows.
- Moderation risk: destructive automation, identity or history proxies, missing appeal paths.

Rules and review requirements: [Auditor rules](docs/AUDITOR_RULES.md).

### From finding to patch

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
| `skills/` | Agent skills for triage and auditing |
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
