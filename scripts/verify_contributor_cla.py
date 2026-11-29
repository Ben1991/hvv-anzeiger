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
import time
from http.client import HTTPSConnection
from pathlib import Path
from typing import Any
from urllib.parse import quote

API_ROOT = "https://api.github.com"
CLA_RIGHTS_HOLDER = "Ben1991"
DEPENDABOT_LOGIN = "dependabot[bot]"
MAX_PULL_REQUEST_COMMITS = 250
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
    "does not need to grant those rights to himself",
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


def verify_commit_count(expected: object, actual: int) -> None:
    """Fail closed when GitHub's capped PR commit endpoint may omit authors."""
    if not isinstance(expected, int) or isinstance(expected, bool):
        raise ValueError(
            "GitHub did not provide the pull request's total commit count."
        )
    if expected > MAX_PULL_REQUEST_COMMITS or actual > MAX_PULL_REQUEST_COMMITS:
        raise ValueError(
            f"PR has {expected} commits; GitHub's PR commit API is capped at "
            f"{MAX_PULL_REQUEST_COMMITS}. Split the PR so every author can be checked."
        )
    if expected != actual:
        raise ValueError(
            f"GitHub reports {expected} PR commits but returned {actual}; "
            "cannot verify every contributor."
        )


def is_verified_dependabot_update(
    pull_request: dict[str, Any], commits: list[dict[str, Any]]
) -> bool:
    """Recognize only bot-authored Dependabot branch PRs without human co-authors."""
    author = pull_request.get("user") or {}
    head = pull_request.get("head") or {}
    if (
        str(author.get("login", "")).casefold() != DEPENDABOT_LOGIN.casefold()
        or author.get("type") != "Bot"
        or not str(head.get("ref", "")).startswith("dependabot/")
        or not commits
    ):
        return False

    for item in commits:
        commit_author = item.get("author") or {}
        message = str(item.get("commit", {}).get("message", ""))
        if str(
            commit_author.get("login", "")
        ).casefold() != DEPENDABOT_LOGIN.casefold() or COAUTHOR_RE.search(message):
            return False
    return True


def acceptance_text(version: str, username: str) -> str:
    """Canonical statement contributors must post on the pull request."""
    return (
        f"I have read and agree to CLA.md version {version}, including for my "
        "copyrightable contributions in this pull request and later updates to them. "
        f"My GitHub account is @{username}, and I confirm that I am authorized to "
        "grant the rights described in it."
    ).casefold()


def valid_acceptance_comment(
    comment: dict[str, Any], contributors: dict[str, str], version: str
) -> str | None:
    """Return the contributor login only for their own exact current-PR assent."""
    commenter = (comment.get("user") or {}).get("login")
    body = normalize_comment(str(comment.get("body", "")))
    account_match = re.search(r"my github account is @([a-z0-9-]+)", body)
    if not isinstance(commenter, str) or account_match is None:
        return None
    claimed_login = account_match.group(1)
    account_key = claimed_login.casefold()
    if account_key not in contributors or commenter.casefold() != account_key:
        return None
    if acceptance_text(version, claimed_login) not in body:
        return None
    return contributors[account_key]


def missing_acceptances(
    contributors: dict[str, str],
    comments: list[dict[str, Any]],
    version: str,
    exempt_logins: set[str] | None = None,
) -> list[str]:
    """Return unaccepted contributors, excluding only named project/bot identities."""
    accepted = {
        valid_login.casefold()
        for comment in comments
        if (valid_login := valid_acceptance_comment(comment, contributors, version))
    }
    exempted = {CLA_RIGHTS_HOLDER.casefold()}
    if exempt_logins:
        exempted.update(login.casefold() for login in exempt_logins)
    return [
        login
        for key, login in contributors.items()
        if key not in exempted and key not in accepted
    ]


def github_api_json(path: str, token: str, method: str = "GET") -> Any:
    """Call GitHub REST API with the least-privileged workflow token."""
    connection = HTTPSConnection("api.github.com", timeout=20)
    try:
        connection.request(
            method,
            path,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "User-Agent": "hvv-anzeiger-contributor-cla-check",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        response = connection.getresponse()
        if response.status not in (200, 201, 202, 204):
            raise RuntimeError(
                f"GitHub API request failed with HTTP {response.status}."
            )
        response_body = response.read().decode("utf-8")
        return json.loads(response_body) if response_body else {}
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


def github_api_workflow_runs(path: str, token: str) -> dict[str, list[dict[str, Any]]]:
    """Fetch every workflow-run page, failing closed if the page cap is hit."""
    runs: list[dict[str, Any]] = []
    separator = "&" if "?" in path else "?"
    for page in range(1, 101):
        payload = github_api_json(
            f"{path}{separator}per_page=100&page={page}", token
        )
        if not isinstance(payload, dict) or not isinstance(
            payload.get("workflow_runs"), list
        ):
            raise RuntimeError(f"GitHub API returned invalid workflow runs for {path}.")
        page_runs = payload["workflow_runs"]
        runs.extend(page_runs)
        if len(page_runs) < 100:
            return {"workflow_runs": runs}
    raise RuntimeError(f"GitHub API returned too many workflow-run pages for {path}.")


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
        pull_request = github_api_json(pr_path, token)
        commits = github_api_pages(f"{pr_path}/commits", token)
        verify_commit_count(pull_request.get("commits"), len(commits))
        comments = github_api_pages(
            f"/repos/{repo_path}/issues/{number}/comments", token
        )
        contributors, identity_problems = collect_contributors(pull_request, commits)
        bot_exemptions = (
            {DEPENDABOT_LOGIN}
            if is_verified_dependabot_update(pull_request, commits)
            else set()
        )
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

    missing = missing_acceptances(
        contributors, comments, version, exempt_logins=bot_exemptions
    )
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

    exempted = {
        CLA_RIGHTS_HOLDER.casefold(),
        *(name.casefold() for name in bot_exemptions),
    }
    required_contributors = sum(
        login.casefold() not in exempted for login in contributors.values()
    )
    print(
        f"CLA check passed for {required_contributors} non-owner contributor(s). "
        f"@{CLA_RIGHTS_HOLDER} is exempt as the rights holder."
    )
    return 0


def latest_cla_run_for_pr(
    runs: dict[str, Any], pull_number: int, head_sha: str
) -> dict[str, Any] | None:
    """Select the newest trusted CLA workflow run for this PR head SHA."""
    matching = []
    for run in runs.get("workflow_runs", []):
        if run.get("event") != "pull_request_target":
            continue
        associated = run.get("pull_requests") or []
        if any(
            item.get("number") == pull_number
            and (item.get("head") or {}).get("sha") == head_sha
            for item in associated
        ):
            matching.append(run)
    return max(matching, key=lambda run: str(run.get("created_at", "")), default=None)


def recheck_after_comment() -> int:
    """Re-run failed CI jobs after all current-PR CLA acceptances are present."""
    token = os.environ.get("GITHUB_TOKEN", "")
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    if not token or not re.fullmatch(r"[^/]+/[^/]+", repository) or not event_path:
        print(
            "Required issue-comment workflow environment is missing.", file=sys.stderr
        )
        return 2

    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
        issue = event.get("issue") or {}
        comment = event.get("comment") or {}
        if not issue.get("pull_request"):
            print("Comment is not attached to a pull request; no rerun needed.")
            return 0
        number = int(issue["number"])
        repo_path = quote(repository, safe="/")
        pr_path = f"/repos/{repo_path}/pulls/{number}"
        pull_request = github_api_json(pr_path, token)
        if pull_request.get("state") != "open":
            print("Pull request is no longer open; no rerun needed.")
            return 0
        commits = github_api_pages(f"{pr_path}/commits", token)
        verify_commit_count(pull_request.get("commits"), len(commits))
        contributors, identity_problems = collect_contributors(pull_request, commits)
        if identity_problems:
            raise ValueError(
                "Cannot verify every commit author; fix the PR author metadata first."
            )
        version = current_cla_version((ROOT / "CLA.md").read_text(encoding="utf-8"))
        comments = github_api_pages(
            f"/repos/{repo_path}/issues/{number}/comments", token
        )
        bot_exemptions = (
            {DEPENDABOT_LOGIN}
            if is_verified_dependabot_update(pull_request, commits)
            else set()
        )
        accepted_login = valid_acceptance_comment(comment, contributors, version)
        if (
            accepted_login is None
            or accepted_login.casefold() == CLA_RIGHTS_HOLDER.casefold()
        ):
            print("Comment is not a new valid contributor acceptance; no rerun needed.")
            return 0
        missing = missing_acceptances(
            contributors, comments, version, exempt_logins=bot_exemptions
        )
        if missing:
            print(
                "Not rerunning yet; waiting for valid acceptance from: "
                + ", ".join(f"@{login}" for login in missing)
            )
            return 0

        head_sha = str(pull_request.get("head", {}).get("sha", ""))
        if not head_sha:
            raise ValueError("GitHub did not provide the pull request head SHA.")
        runs_path = (
            f"/repos/{repo_path}/actions/workflows/contributor-cla.yml/runs"
            "?event=pull_request_target"
        )
        runs_data = github_api_workflow_runs(runs_path, token)
        run = latest_cla_run_for_pr(runs_data, number, head_sha)
        if run is None:
            print(
                "No trusted CLA workflow run exists for this PR head yet; "
                "no rerun needed."
            )
            return 0
        for _ in range(40):
            if run.get("status") == "completed":
                break
            time.sleep(15)
            runs_data = github_api_workflow_runs(runs_path, token)
            run = latest_cla_run_for_pr(runs_data, number, head_sha)
            if run is None:
                raise ValueError(
                    "The current-head CI run disappeared before completion."
                )
        if run.get("status") != "completed":
            raise ValueError(
                "The current-head CI run did not finish within ten minutes."
            )
        if run.get("conclusion") == "success":
            print("Current-head CI already passed; no rerun needed.")
            return 0
        run_id = run.get("id")
        if not isinstance(run_id, int):
            raise ValueError("GitHub did not provide a CI run ID to rerun.")
        github_api_json(
            f"/repos/{repo_path}/actions/runs/{run_id}/rerun-failed-jobs",
            token,
            method="POST",
        )
        print(f"Queued failed CI jobs for rerun on PR head {head_sha[:12]}.")
        return 0
    except (OSError, json.JSONDecodeError, KeyError, ValueError, RuntimeError) as error:
        print(f"CLA comment recheck could not complete: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--recheck-comment"]:
        raise SystemExit(recheck_after_comment())
    raise SystemExit(main())
