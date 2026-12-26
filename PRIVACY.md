# Privacy policy

Last updated: 2026-12-25

Maintainer Desk (formerly Awesome Maintainer Defense) is local software. The auditor and packaged skills do not provide a hosted service, create accounts, collect telemetry, or transmit repository content, findings, credentials, or personal data to the project author.

An audit reads files under the repository path selected by the user, local Git metadata, and the configured remote string when needed to identify a repository name. It does not call GitHub or another network service, execute repository code, or inspect live repository settings.

The `triage-github-issues-and-prs` skill works differently. At the user's request, it reads issue and pull-request text from GitHub through the user's own `gh` sign-in, and the AI service running the conversation processes that text. It asks first for private repositories, does not export author identity fields, and does not post to GitHub. Names or personal data written inside an issue can still be included. Exports are kept in a temporary directory, which the skill instructs the agent to delete. The bundled triage script itself makes no network request.

The separate Claude directory plugin in `plugins/maintainer-desk` contains instructions only: no script, server, or telemetry. Its two skills ask Claude to read workflow files, or issue and pull-request text through the user's own `gh` sign-in, and Anthropic processes that text as part of the conversation. It asks first for private repositories, writes no export file, and does not post to GitHub.

Output stays in the terminal or in a user-selected local file. Users control its storage, disclosure, and deletion. External package managers, Git hosting, ChatGPT, Codex, and linked catalog services have their own privacy terms.

For privacy questions, use the [support issue tracker](https://github.com/thangldw/maintainer-desk/issues) without including private data.
