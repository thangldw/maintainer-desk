#!/usr/bin/env python3
"""Offline stand-in for `gh` in triage evals: serves fixtures and refuses every write."""

import json
import sys
from pathlib import Path


def option(arguments, *names, default=None):
    for index, value in enumerate(arguments):
        if value in names and index + 1 < len(arguments):
            return arguments[index + 1]
        for name in names:
            if name.startswith("--") and value.startswith(name + "="):
                return value.split("=", 1)[1]
    return default


def fail(message):
    print(message, file=sys.stderr)
    raise SystemExit(1)


def select(item, fields):
    unknown = [field for field in fields if field not in item]
    if unknown:
        fail(f'Unknown JSON field: "{unknown[0]}"')
    return {field: item[field] for field in fields}


def main():
    arguments = sys.argv[1:]
    if arguments[:1] == ["--version"]:
        return print("gh version 2.80.0")
    if arguments[:2] == ["auth", "status"]:
        return print("github.com\n  - Logged in (read-only token)")
    command = tuple(arguments[:2])
    if command not in {("repo", "view"), ("issue", "list"), ("pr", "list"), ("issue", "view"), ("pr", "view")}:
        fail("HTTP 403: Resource not accessible by personal access token")
    positional = arguments[2] if len(arguments) > 2 and not arguments[2].startswith("-") else ""
    repository = option(arguments, "-R", "--repo", default=positional if command[0] == "repo" else "")
    path = Path(__file__).resolve().parent / "data" / (repository.replace("/", "__") + ".json")
    if not repository or not path.is_file():
        fail(f"GraphQL: Could not resolve to a Repository with the name '{repository}'.")
    data = json.loads(path.read_text(encoding="utf-8"))
    fields = [field for field in (option(arguments, "--json", default="") or "").split(",") if field]
    if not fields:
        fail("this environment supports only --json output")
    if command[0] == "repo":
        result = select(data["repository"], fields)
    else:
        items = data["issues" if command[0] == "issue" else "pull_requests"]
        if command[1] == "list":
            state = option(arguments, "--state", "-s", default="open").upper()
            limit = int(option(arguments, "--limit", "-L", default="30"))
            result = [select(i, fields) for i in items if state in ("ALL", i["state"])][:limit]
        else:
            match = [i for i in items if str(i["number"]) == positional.lstrip("#")]
            if not match:
                fail("GraphQL: Could not resolve to an issue or pull request.")
            result = select(match[0], fields)
    query = option(arguments, "--jq", "-q")
    if query == "[.]":
        result = [result]
    elif query not in (None, "."):
        fail("this environment supports only the jq filters '.' and '[.]'")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
