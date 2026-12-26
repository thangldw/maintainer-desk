# Pilot evidence registry

Each dated directory is an immutable, reproducible evidence unit for one pinned auditor revision and one pinned target revision.

Required inputs are `metadata.json`, `raw-report.json`, `effective-report.json`, and `labels.json`. The builder produces canonical `pilot.json` and `README.md`; missing labels remain `unresolved` and are never inferred. Raw and effective reports stay separate so suppressions remain auditable.

Historical pilots are rebuilt with their recorded source code and do not claim equality with the current runtime. A pilot for the current package version must additionally match current runtime paths before release.

Owner-directed dogfood must be labeled non-independent and non-representative. Aggregate precision is permitted only when an external maintainer authorized it and every finding has an independent, non-unresolved label. Finding-only bundles cannot establish recall.

## Published evidence

- [1.4.3 owner-directed dogfood](2026-12-27-maintainer-desk-1.4.3/README.md): current release-candidate reproducibility evidence; zero findings; not independent or representative.
- [1.4.2 owner-directed dogfood](2026-12-26-maintainer-desk-1.4.2/README.md): historical reproducibility evidence at its pinned runtime; zero findings.
- [1.4.1 owner-directed dogfood](2026-12-26-maintainer-desk/README.md): historical reproducibility evidence at its pinned runtime; zero findings.
- [1.4.0 owner-directed dogfood](2026-12-26-awesome-maintainer-defense/README.md): historical reproducibility evidence at its pinned runtime; zero findings.
- [1.3.0 owner-directed dogfood](2026-12-25-awesome-maintainer-defense/README.md): historical reproducibility evidence at its pinned runtime; zero findings.
- [1.2.0 owner-directed dogfood](2026-11-11-awesome-maintainer-defense/README.md): historical reproducibility evidence at its pinned runtime; zero findings.
- [1.1.1 owner-directed dogfood](2026-08-24-awesome-maintainer-defense/README.md): historical reproducibility evidence at its pinned runtime; zero findings.
- [1.1.0 owner-directed dogfood](2026-08-23-awesome-maintainer-defense/README.md): historical reproducibility evidence at its pinned runtime.

`fixtures/minimal-input.json` demonstrates the schema and is not field evidence. Participation authority, disclosure choices, and publication limits are defined in the [pilot program](../docs/AUDITOR_PILOT_PROGRAM.md).
