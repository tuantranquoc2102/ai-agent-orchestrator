from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from typing import Optional

from github import Github, GithubException, UnknownObjectException

logger = logging.getLogger(__name__)


_MAX_RETRIES = 3
_RETRY_DELAY = 1  # seconds


class GitMCPError(Exception):
    """Base exception for GitMCP operations."""


class GitMCPAuthError(GitMCPError):
    """Raised when GitHub authentication fails."""


class GitMCPDeployError(GitMCPError):
    """Raised when code deployment fails."""


class GitMCP:
    """MCP connector for GitHub – handles repo creation and code deployment."""

    def __init__(
        self,
        token: Optional[str] = None,
        repo_name: Optional[str] = None,
    ) -> None:
        resolved_token = token or os.getenv("GITHUB_TOKEN")
        if not resolved_token:
            raise GitMCPAuthError(
                "GitHub token is required. Pass it directly or set GITHUB_TOKEN env var."
            )
        self.gh = Github(resolved_token)
        self.repo_name = repo_name or os.getenv("GITHUB_REPO_NAME", "my-cms-generated-project")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def deploy_code(
        self,
        files_dict: dict[str, str],
        *,
        branch: Optional[str] = None,
        base_branch: str = "main",
        commit_prefix: str = "",
    ) -> dict[str, str]:
        """Push files to a new feature branch on a GitHub repository.

        Args:
            files_dict: Mapping of file paths to their content.
            branch: Target branch name. Auto-generated if not provided.
            base_branch: Branch to create the new branch from (default: main).
            commit_prefix: Optional prefix for commit messages.

        Returns:
            Dict with keys: repo_url, branch, compare_url.

        Raises:
            GitMCPDeployError: If any step of the deployment fails.
        """
        if not files_dict:
            raise GitMCPDeployError("files_dict must not be empty.")

        if branch is None:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            branch = f"gen/{ts}"

        logger.info("Deploying to branch '%s'…", branch)

        try:
            user = self.gh.get_user()
            repo = self._get_or_create_repo(user)
            self._ensure_branch(repo, branch, base_branch)
            self._push_files(repo, files_dict, branch=branch, commit_prefix=commit_prefix)

            repo_url = f"https://github.com/{user.login}/{self.repo_name}"
            compare_url = f"{repo_url}/compare/{base_branch}...{branch}"

            logger.info("Code deployed successfully to %s (branch: %s)", repo_url, branch)
            return {
                "repo_url": repo_url,
                "branch": branch,
                "compare_url": compare_url,
            }
        except GitMCPError:
            raise
        except GithubException as exc:
            raise GitMCPDeployError(f"GitHub API error: {exc.data}") from exc
        except Exception as exc:
            raise GitMCPDeployError(f"Unexpected error during deployment: {exc}") from exc

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_or_create_repo(self, user):
        """Return the repo object, creating it if it does not exist."""
        try:
            repo = user.get_repo(self.repo_name)
            logger.debug("Found existing repo: %s", self.repo_name)
        except UnknownObjectException:
            repo = user.create_repo(self.repo_name, private=True, auto_init=True)
            logger.info("Created new repository: %s", self.repo_name)
        return repo

    def _ensure_branch(self, repo, branch: str, base_branch: str) -> None:
        """Create *branch* from *base_branch* if it doesn't already exist."""
        try:
            repo.get_branch(branch)
            logger.debug("Branch '%s' already exists", branch)
        except GithubException:
            # Get the SHA of the base branch's HEAD
            base_ref = repo.get_branch(base_branch)
            repo.create_git_ref(
                ref=f"refs/heads/{branch}",
                sha=base_ref.commit.sha,
            )
            logger.info("Created branch '%s' from '%s'", branch, base_branch)

    def _push_files(
        self,
        repo,
        files_dict: dict[str, str],
        *,
        branch: str = "main",
        commit_prefix: str = "",
    ) -> None:
        """Create or update each file in *files_dict* with retry on conflict."""
        prefix = f"{commit_prefix} " if commit_prefix else ""
        for path, content in files_dict.items():
            self._push_single_file(repo, path, content, branch=branch, prefix=prefix)

    def _push_single_file(
        self,
        repo,
        path: str,
        content: str,
        *,
        branch: str,
        prefix: str,
    ) -> None:
        """Push a single file with retry logic for SHA conflicts."""
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                try:
                    contents = repo.get_contents(path, ref=branch)
                    repo.update_file(
                        path,
                        f"{prefix}Update {path}",
                        content,
                        contents.sha,
                        branch=branch,
                    )
                    logger.debug("Updated file: %s", path)
                except (UnknownObjectException, GithubException) as exc:
                    if isinstance(exc, GithubException) and not isinstance(exc, UnknownObjectException):
                        if exc.status != 404:
                            raise
                    repo.create_file(
                        path,
                        f"{prefix}Initial commit {path}",
                        content,
                        branch=branch,
                    )
                    logger.debug("Created file: %s", path)
                return  # success
            except GithubException as exc:
                if exc.status in (409, 422) and attempt < _MAX_RETRIES:
                    logger.warning(
                        "Conflict pushing '%s' (attempt %d/%d), retrying…",
                        path, attempt, _MAX_RETRIES,
                    )
                    time.sleep(_RETRY_DELAY * attempt)
                    continue
                raise GitMCPDeployError(
                    f"Failed to push file '{path}': {exc.data}"
                ) from exc