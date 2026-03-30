"""Tests for mcp.git_mcp module."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from github import GithubException, UnknownObjectException

from mcp.git_mcp import GitMCP, GitMCPAuthError, GitMCPDeployError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def mock_github():
    """Patch the Github client so no real HTTP calls are made."""
    with patch("mcp.git_mcp.Github") as gh_cls:
        gh_instance = MagicMock()
        gh_cls.return_value = gh_instance

        user = MagicMock()
        user.login = "testuser"
        gh_instance.get_user.return_value = user

        repo = MagicMock()
        user.get_repo.return_value = repo

        # Default: _ensure_branch succeeds (branch already exists)
        branch_obj = MagicMock()
        branch_obj.commit.sha = "abc000"
        repo.get_branch.return_value = branch_obj

        yield {
            "gh_cls": gh_cls,
            "gh": gh_instance,
            "user": user,
            "repo": repo,
        }


@pytest.fixture()
def git_mcp(mock_github):
    """Return a GitMCP instance backed by the mocked Github client."""
    return GitMCP(token="fake-token", repo_name="test-repo")


# ---------------------------------------------------------------------------
# __init__ tests
# ---------------------------------------------------------------------------

class TestGitMCPInit:

    def test_init_with_explicit_token(self, mock_github):
        mcp = GitMCP(token="my-token")
        mock_github["gh_cls"].assert_called_once_with("my-token")

    def test_init_with_env_token(self, mock_github):
        with patch.dict(os.environ, {"GITHUB_TOKEN": "env-token"}):
            mcp = GitMCP()
            mock_github["gh_cls"].assert_called_once_with("env-token")

    def test_init_without_token_raises(self, mock_github):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(GitMCPAuthError, match="GitHub token is required"):
                GitMCP()

    def test_init_repo_name_from_env(self, mock_github):
        with patch.dict(os.environ, {"GITHUB_REPO_NAME": "custom-repo"}):
            mcp = GitMCP(token="t")
            assert mcp.repo_name == "custom-repo"

    def test_init_repo_name_explicit(self, mock_github):
        mcp = GitMCP(token="t", repo_name="explicit-repo")
        assert mcp.repo_name == "explicit-repo"

    def test_init_repo_name_default(self, mock_github):
        with patch.dict(os.environ, {}, clear=True):
            # Need token to avoid auth error
            mcp = GitMCP(token="t")
            assert mcp.repo_name == "my-cms-generated-project"


# ---------------------------------------------------------------------------
# deploy_code tests
# ---------------------------------------------------------------------------

class TestDeployCode:

    def test_deploy_creates_new_files(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})

        result = git_mcp.deploy_code({"src/app.js": "console.log('hi')"})

        assert result["repo_url"] == "https://github.com/testuser/test-repo"
        assert "branch" in result
        assert "compare_url" in result
        repo.create_file.assert_called_once()
        args = repo.create_file.call_args
        assert args[0][0] == "src/app.js"

    def test_deploy_updates_existing_files(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        contents = MagicMock()
        contents.sha = "abc123"
        repo.get_contents.return_value = contents

        result = git_mcp.deploy_code({"README.md": "# Hello"})

        assert result["repo_url"] == "https://github.com/testuser/test-repo"
        repo.update_file.assert_called_once()
        args = repo.update_file.call_args
        assert args[0][0] == "README.md"
        assert args[0][3] == "abc123"

    def test_deploy_multiple_files(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})

        files = {"a.js": "a", "b.js": "b", "c.js": "c"}
        git_mcp.deploy_code(files)

        assert repo.create_file.call_count == 3

    def test_deploy_empty_dict_raises(self, git_mcp):
        with pytest.raises(GitMCPDeployError, match="must not be empty"):
            git_mcp.deploy_code({})

    def test_deploy_creates_repo_when_missing(self, git_mcp, mock_github):
        user = mock_github["user"]
        new_repo = MagicMock()
        branch_obj = MagicMock()
        branch_obj.commit.sha = "init-sha"
        new_repo.get_branch.return_value = branch_obj
        new_repo.get_contents.side_effect = UnknownObjectException(404, {}, {})
        user.get_repo.side_effect = UnknownObjectException(404, {}, {})
        user.create_repo.return_value = new_repo

        result = git_mcp.deploy_code({"file.txt": "content"})

        user.create_repo.assert_called_once_with("test-repo", private=True, auto_init=True)
        assert "testuser" in result["repo_url"]

    def test_deploy_with_custom_branch(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})

        result = git_mcp.deploy_code({"f.txt": "x"}, branch="develop")

        assert result["branch"] == "develop"
        call_kwargs = repo.create_file.call_args
        assert call_kwargs[1]["branch"] == "develop"

    def test_deploy_with_commit_prefix(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})

        git_mcp.deploy_code({"f.txt": "x"}, commit_prefix="[CI]")

        call_args = repo.create_file.call_args[0]
        assert call_args[1].startswith("[CI] ")

    def test_deploy_github_api_error_raises(self, git_mcp, mock_github):
        mock_github["gh"].get_user.side_effect = GithubException(
            500, {"message": "server error"}, {}
        )

        with pytest.raises(GitMCPDeployError, match="GitHub API error"):
            git_mcp.deploy_code({"f.txt": "x"})

    def test_deploy_file_push_error_raises(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        repo.get_contents.side_effect = GithubException(
            403, {"message": "forbidden"}, {}
        )

        with pytest.raises(GitMCPDeployError, match="Failed to push file"):
            git_mcp.deploy_code({"secret.txt": "x"})

    def test_deploy_empty_repo_creates_files(self, git_mcp, mock_github):
        """When repo is brand new (empty), get_contents returns 404 GithubException."""
        repo = mock_github["repo"]
        repo.get_contents.side_effect = GithubException(
            404, {"message": "This repository is empty."}, {}
        )

        result = git_mcp.deploy_code({"app.js": "hello"})

        assert result["repo_url"] == "https://github.com/testuser/test-repo"
        repo.create_file.assert_called_once()

    def test_deploy_auto_generates_branch_name(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})
        # _ensure_branch: branch not found -> create from main
        repo.get_branch.side_effect = [
            GithubException(404, {}, {}),  # new branch not found
            MagicMock(commit=MagicMock(sha="main-sha")),  # base branch
        ]

        result = git_mcp.deploy_code({"f.txt": "x"})

        assert result["branch"].startswith("gen/")
        assert "compare_url" in result
        repo.create_git_ref.assert_called_once()

    def test_deploy_creates_branch_from_base(self, git_mcp, mock_github):
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})
        base_branch = MagicMock()
        base_branch.commit.sha = "base-sha-123"
        repo.get_branch.side_effect = [
            GithubException(404, {}, {}),  # feature branch not found
            base_branch,                    # base branch found
        ]

        result = git_mcp.deploy_code({"f.txt": "x"}, branch="feat/cms", base_branch="develop")

        assert result["branch"] == "feat/cms"
        assert "develop...feat/cms" in result["compare_url"]
        repo.create_git_ref.assert_called_once_with(
            ref="refs/heads/feat/cms", sha="base-sha-123"
        )

    @patch("mcp.git_mcp.time.sleep")
    def test_deploy_retries_on_409_conflict(self, mock_sleep, git_mcp, mock_github):
        """When create_file gets 409 conflict, should retry and succeed."""
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})
        # First create_file fails with 409, second succeeds
        repo.create_file.side_effect = [
            GithubException(409, {"message": "conflict"}, {}),
            {"content": MagicMock(), "commit": MagicMock()},
        ]

        git_mcp.deploy_code({"f.txt": "x"})

        assert repo.create_file.call_count == 2
        mock_sleep.assert_called_once()

    @patch("mcp.git_mcp.time.sleep")
    def test_deploy_retries_on_422_conflict(self, mock_sleep, git_mcp, mock_github):
        """When update gets 422, should retry and succeed."""
        repo = mock_github["repo"]
        contents = MagicMock()
        contents.sha = "old-sha"
        # First get_contents works, update fails with 422, then retry works
        repo.get_contents.return_value = contents
        repo.update_file.side_effect = [
            GithubException(422, {"message": "sha mismatch"}, {}),
            {"content": MagicMock(), "commit": MagicMock()},
        ]

        git_mcp.deploy_code({"f.txt": "x"})

        assert repo.update_file.call_count == 2

    @patch("mcp.git_mcp.time.sleep")
    def test_deploy_fails_after_max_retries(self, mock_sleep, git_mcp, mock_github):
        """After max retries, should raise GitMCPDeployError."""
        repo = mock_github["repo"]
        repo.get_contents.side_effect = UnknownObjectException(404, {}, {})
        repo.create_file.side_effect = GithubException(409, {"message": "conflict"}, {})

        with pytest.raises(GitMCPDeployError, match="Failed to push file"):
            git_mcp.deploy_code({"f.txt": "x"})

        assert repo.create_file.call_count == 3  # _MAX_RETRIES = 3


# ---------------------------------------------------------------------------
# _get_or_create_repo tests
# ---------------------------------------------------------------------------

class TestGetOrCreateRepo:

    def test_returns_existing_repo(self, git_mcp, mock_github):
        user = mock_github["user"]
        repo = git_mcp._get_or_create_repo(user)
        user.get_repo.assert_called_once_with("test-repo")
        assert repo is mock_github["repo"]

    def test_creates_repo_on_not_found(self, git_mcp, mock_github):
        user = mock_github["user"]
        user.get_repo.side_effect = UnknownObjectException(404, {}, {})
        new_repo = MagicMock()
        user.create_repo.return_value = new_repo

        repo = git_mcp._get_or_create_repo(user)

        user.create_repo.assert_called_once_with("test-repo", private=True, auto_init=True)
        assert repo is new_repo
