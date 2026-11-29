#!/usr/bin/env python3
# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

"""Require each pull request contributor to accept the current project CLA."""

from __future__ import annotations

import json
import os
import re
import sys
from http.client import HTTPSConnection
from pathlib import Path
from typing import Any
from urllib.parse import quote

API_ROOT = "https://api.github.com"
CLA_RIGHTS_HOLDER = "Ben1991"
ROOT = Path(__file__).resolve().parents[1]
VERSION_RE = re.compile(r"(?m)^Version\s+(\d+\.\d+)\b")
COAUTHOR_RE = re.compile(r"(?im)^Co-authored-by:\s*[^<>]*<([^<>]+)>\s*$")
NOREPLY_RE = re.compile(
    r"^(?:\d+\+)?([A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)"
    r"@users\.noreply\.github\.com$",
    re.IGNORECASE,
)
REQUIRED_CLA_TEXT = (
    "## copyright and license grant",
    "you retain the copyright",
    "non-exclusive, worldwide, perpetual, irrevocable, royalty-free",
    "commercial use",
    "grant sublicenses",
    "including for my copyrightable contributions in this pull request",
)


def normalize_comment(body: str) -> str:
    """Normalize whitespace and Markdown quote prefixes for acceptance matching."""
    unquoted = re.sub(r"(?m)^\s*>\s?", "", body)
    return " ".join(unquoted.split()).casefold()


def current_cla_version(cla_text: str) -> str:
    """Return the version declared by CLA.md after checking its required terms."""
    missing = [
        marker for marker in REQUIRED_CLA_TEXT if marker not in cla_text.casefold()
    ]
    if missing:
        raise ValueError(
            "CLA.md is missing required grant language: " + ", ".join(missing)
        )
    match = VERSION_RE.search(cla_text)
    if match is None:
        raise ValueError(
            "CLA.md does not declare a numeric version such as 'Version 1.0'."
        )
    return match.group(1)


def github_username_from_email(email: str) -> str | None:
    """Resolve GitHub's supported no-reply email formats to a login."""
    match = NOREPLY_RE.fullmatch(email.strip())
    return match.group(1) if match else None


def collect_contributors(
    pull_request: dict[str, Any], commits: list[dict[str, Any]]
) -> tuple[dict[str, str], list[str]]:
    """Collect PR author, commit authors, and resolvable co-authors."""
    contributors: dict[str, str] = {}
    problems: list[str] = []

    def add(login: str) -> None:
        contributors.setdefault(login.casefold(), login)

    author_login = pull_request.get("user", {}).get("login")
    if not isinstance(author_login, str) or not author_login:
        problems.append("the pull request author has no resolvable GitHub login")
    else:
        add(author_login)

    for item in commits:
        sha = str(item.get("sha", "unknown"))[:12]
        author = item.get("author") or {}
        login = author.get("login")
        commit_author = item.get("commit", {}).get("author") or {}
        if isinstance(login, str) and login:
            add(login)
        else:
            login = github_username_from_email(str(commit_author.get("email", "")))
            if login:
                add(login)
            else:
                problems.append(
                    f"commit {sha} has an author that GitHub cannot map to a login"
                )

        message = str(item.get("commit", {}).get("message", ""))
        for email in COAUTHOR_RE.findall(message):
            coauthor = github_username_from_email(email)
            if coauthor:
                add(coauthor)
            else:
                problems.append(
                    f"commit {sha} has a co-author without a GitHub no-reply address"
                )

    return contributors, problems


def acceptance_text(version: str, username: str) -> str:
    """Canonical statement contributors must post on the pull request."""
    return (
        f"I have read and agree to CLA.md version {version}, including for my "
        "copyrightable contributions in this pull request and later updates to them. "
        f"My GitHub account is @{username}, and I confirm that I am authorized to "
        "grant the rights described in it."
    ).casefold()


def missing_acceptances(
    contributors: dict[str, str], comments: list[dict[str, Any]], version: str
) -> list[str]:
    """Return contributors without their own valid, current-PR acceptance comment."""
    accepted: set[str] = set()
    for comment in comments:
        commenter = comment.get("user", {}).get("login")
        body = normalize_comment(str(comment.get("body", "")))
        account_match = re.search(r"my github account is @([a-z0-9-]+)", body)
        if not isinstance(commenter, str) or account_match is None:
            continue
        claimed_login = account_match.group(1)
        account_key = claimed_login.casefold()
        if account_key not in contributors or commenter.casefold() != account_key:
            continue
        if acceptance_text(version, claimed_login) in body:
            accepted.add(account_key)

    rights_holder = CLA_RIGHTS_HOLDER.casefold()
    return [
        login
        for key, login in contributors.items()
        if key != rights_holder and key not in accepted
    ]


def github_api_json(path: str, token: str) -> Any:
    """Fetch one GitHub REST API page with the read-only workflow token."""
    connection = HTTPSConnection("api.github.com", timeout=20)
    try:
        connection.request(
            "GET",
            path,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "hvv-anzeiger-contributor-cla-check",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(
                f"GitHub API request failed with HTTP {response.status}."
            )
        return json.loads(response.read().decode("utf-8"))
    finally:
        connection.close()


def github_api_pages(path: str, token: str) -> list[dict[str, Any]]:
    """Fetch a paginated list endpoint, failing closed if the page cap is hit."""
    items: list[dict[str, Any]] = []
    repo_path = path
    for page in range(1, 101):
        separator = "&" if "?" in repo_path else "?"
        payload = github_api_json(
            f"{repo_path}{separator}per_page=100&page={page}", token
        )
        if not isinstance(payload, list):
            raise RuntimeError(f"GitHub API returned an invalid list for {repo_path}.")
        items.extend(payload)
        if len(payload) < 100:
            return items
    raise RuntimeError(f"GitHub API returned too many pages for {repo_path}.")


def main() -> int:
    """Check this pull request's authors against valid CLA comments."""
    token = os.environ.get("GITHUB_TOKEN", "")
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    number = os.environ.get("GITHUB_PR_NUMBER", "")
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    if (
        not token
        or not re.fullmatch(r"[^/]+/[^/]+", repository)
        or not number
        or not event_path
    ):
        print("Required GitHub Actions environment is missing.", file=sys.stderr)
        return 2

    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
        pull_request = event.get("pull_request")
        if (
            not isinstance(pull_request, dict)
            or str(pull_request.get("number")) != number
        ):
            raise ValueError("Event payload does not match the pull request number.")
        repo_path = quote(repository, safe="/")
        pr_path = f"/repos/{repo_path}/pulls/{number}"
        commits = github_api_pages(f"{pr_path}/commits", token)
        comments = github_api_pages(
            f"/repos/{repo_path}/issues/{number}/comments", token
        )
        contributors, identity_problems = collect_contributors(pull_request, commits)
        version = current_cla_version((ROOT / "CLA.md").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError, RuntimeError) as error:
        print(f"CLA verification could not complete: {error}", file=sys.stderr)
        return 2

    if identity_problems:
        for problem in identity_problems:
            print(f"Cannot verify contributor identity: {problem}", file=sys.stderr)
        print(
            "Use GitHub-linked commit authors and GitHub no-reply co-author trailers.",
            file=sys.stderr,
        )
        return 1

    missing = missing_acceptances(contributors, comments, version)
    if missing:
        print(
            f"Missing valid CLA v{version} acceptance for: "
            + ", ".join(f"@{name}" for name in missing)
        )
        print(
            "Each author must post the exact current-PR acceptance statement "
            "from their own GitHub account."
        )
        return 1

    required_contributors = sum(
        login.casefold() != CLA_RIGHTS_HOLDER.casefold()
        for login in contributors.values()
    )
    print(
        f"CLA check passed for {required_contributors} non-owner contributor(s). "
        f"@{CLA_RIGHTS_HOLDER} is exempt as the rights holder."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
