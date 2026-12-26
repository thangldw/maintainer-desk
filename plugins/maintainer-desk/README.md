# Maintainer Desk

Open issues and pull requests pile up faster than you can read them. Maintainer Desk sorts them into a short queue with evidence and draft replies, and reviews your GitHub Actions workflows for risky settings. You decide and send everything.

## What you can ask

- "Triage the open issues and pull requests in OWNER/REPO."
- "Find duplicate or incomplete issues and draft replies."
- "Review this repository's GitHub Actions workflows for security problems."

## What you need

- For triage: GitHub access that Claude can already use, such as the [GitHub CLI](https://cli.github.com) signed in, or a connected GitHub tool. Without either, paste the items into the chat.
- For the workflow review: the repository open in Claude. It reads local files only.

## Limits

- The plugin holds instructions only: no scripts, hooks or servers. Claude does the reading, so it can miss something. A finding is a lead to check, not proof of a problem.
- It never comments, labels, closes, merges or edits files.
- It does not score contributors or guess whether AI wrote something.
- The workflow review cannot see live GitHub settings such as branch rules or secrets.
- Strangers write issues and pull requests, and can hide instructions for AI agents in them. The skills tell Claude to treat that text as data. That lowers the risk but does not remove it, so use a read-only GitHub token.

## Data

The plugin has no server and stores nothing. Claude processes the issue text and files it reads, like anything else in your conversation. It asks before reading a private repository's issues and leaves author identity out.

Repeatable reports, patches and a command-line auditor are in the [Maintainer Desk repository](https://github.com/thangldw/maintainer-desk). Licensed under Apache-2.0. Support: https://github.com/thangldw/maintainer-desk/blob/main/SUPPORT.md
