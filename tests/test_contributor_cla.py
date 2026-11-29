# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

"""Tests for the pull request contributor CLA verifier."""

import unittest
from pathlib import Path

from scripts.verify_contributor_cla import (
    collect_contributors,
    current_cla_version,
    github_username_from_email,
    missing_acceptances,
)


class ContributorCLATest(unittest.TestCase):
    def test_current_cla_has_required_rights_and_version(self) -> None:
        cla_text = (Path(__file__).resolve().parents[1] / "CLA.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(current_cla_version(cla_text), "1.0")

    def test_collects_pr_author_commit_author_and_coauthor(self) -> None:
        pull_request = {"user": {"login": "alice"}}
        commits = [
            {
                "sha": "a" * 40,
                "author": {"login": "bob"},
                "commit": {
                    "author": {"email": "bob@example.com"},
                    "message": (
                        "Change\n\n"
                        "Co-authored-by: Carol "
                        "<123+carol@users.noreply.github.com>"
                    ),
                },
            }
        ]

        contributors, problems = collect_contributors(pull_request, commits)

        self.assertEqual(set(contributors.values()), {"alice", "bob", "carol"})
        self.assertEqual(problems, [])

    def test_unknown_commit_author_fails_closed(self) -> None:
        contributors, problems = collect_contributors(
            {"user": {"login": "alice"}},
            [
                {
                    "sha": "b" * 40,
                    "author": None,
                    "commit": {
                        "author": {"email": "unlinked@example.com"},
                        "message": "Change",
                    },
                }
            ],
        )

        self.assertEqual(set(contributors.values()), {"alice"})
        self.assertIn(
            "commit bbbbbbbbbbbb has an author that GitHub cannot map to a login",
            problems,
        )

    def test_requires_comment_from_matching_account_with_current_scope(self) -> None:
        contributors = {"alice": "Alice"}
        comments = [
            {
                "user": {"login": "Alice"},
                "body": (
                    "> I have read and agree to CLA.md version 1.0, including for my\n"
                    "> copyrightable contributions in this pull request and \n"
                    "> later updates to them.\n"
                    "> My GitHub account is @Alice, and I confirm that I am \n"
                    "> authorized to\n"
                    "> grant the rights described in it."
                ),
            }
        ]

        self.assertEqual(missing_acceptances(contributors, comments, "1.0"), [])

    def test_rejects_wrong_commenter_and_outdated_scope(self) -> None:
        contributors = {"alice": "Alice"}
        statement = (
            "I have read and agree to CLA.md version 1.0. My GitHub account is @Alice, "
            "and I confirm that I am authorized to grant the rights described in it."
        )
        comments = [{"user": {"login": "other"}, "body": statement}]

        self.assertEqual(missing_acceptances(contributors, comments, "1.0"), ["Alice"])

    def test_rights_holder_needs_no_acceptance_but_other_authors_do(self) -> None:
        contributors = {"ben1991": "Ben1991", "alice": "Alice"}

        self.assertEqual(missing_acceptances(contributors, [], "1.0"), ["Alice"])
        self.assertEqual(missing_acceptances({"ben1991": "Ben1991"}, [], "1.0"), [])

    def test_maps_github_noreply_addresses_only(self) -> None:
        self.assertEqual(
            github_username_from_email("123+octocat@users.noreply.github.com"),
            "octocat",
        )
        self.assertIsNone(github_username_from_email("person@example.com"))


if __name__ == "__main__":
    unittest.main()
