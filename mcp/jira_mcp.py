from __future__ import annotations

import logging
import os
from typing import Any, Optional

import requests
from requests.auth import HTTPBasicAuth

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT = 30  # seconds


class JiraMCPError(Exception):
    """Base exception for JiraMCP operations."""


class JiraMCPConfigError(JiraMCPError):
    """Raised when required configuration is missing."""


class JiraMCPAPIError(JiraMCPError):
    """Raised when Jira API returns an error response."""

    def __init__(self, status_code: int, body: str) -> None:
        self.status_code = status_code
        self.body = body
        super().__init__(f"Jira API error ({status_code}): {body}")


class JiraMCP:
    """MCP connector for Jira – handles issue creation and management."""

    def __init__(
        self,
        *,
        domain: Optional[str] = None,
        email: Optional[str] = None,
        token: Optional[str] = None,
        project_key: Optional[str] = None,
    ) -> None:
        self.domain = (domain or os.getenv("JIRA_DOMAIN", "")).rstrip("/")
        self.email = email or os.getenv("JIRA_EMAIL", "")
        self.token = token or os.getenv("JIRA_API_TOKEN", "")
        self.project_key = project_key or os.getenv("JIRA_PROJECT_KEY", "CMS")

        missing = []
        if not self.domain:
            missing.append("JIRA_DOMAIN")
        if not self.email:
            missing.append("JIRA_EMAIL")
        if not self.token:
            missing.append("JIRA_API_TOKEN")
        if missing:
            raise JiraMCPConfigError(
                f"Missing required Jira config: {', '.join(missing)}. "
                "Pass them directly or set the corresponding env vars."
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def create_task(
        self,
        summary: str,
        description: str,
        *,
        issue_type: str = "Task",
        labels: Optional[list[str]] = None,
        assignee_id: Optional[str] = None,
    ) -> str:
        """Create a Jira issue and return its key (e.g. CMS-42).

        Raises:
            JiraMCPAPIError: If the Jira API responds with a non-201 status.
        """
        logger.info("Creating Jira task: %s", summary)

        payload = self._build_payload(
            summary,
            description,
            issue_type=issue_type,
            labels=labels,
            assignee_id=assignee_id,
        )

        response = requests.post(
            f"{self.domain}/rest/api/3/issue",
            json=payload,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            auth=HTTPBasicAuth(self.email, self.token),
            timeout=_REQUEST_TIMEOUT,
        )

        if response.status_code == 201:
            key = response.json()["key"]
            logger.info("Created Jira issue: %s", key)
            return key

        raise JiraMCPAPIError(response.status_code, response.text)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_payload(
        self,
        summary: str,
        description: str,
        *,
        issue_type: str = "Task",
        labels: Optional[list[str]] = None,
        assignee_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Build the Jira issue creation payload."""
        fields: dict[str, Any] = {
            "project": {"key": self.project_key},
            "summary": summary,
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"text": description, "type": "text"}],
                    }
                ],
            },
            "issuetype": {"name": issue_type},
        }
        if labels:
            fields["labels"] = labels
        if assignee_id:
            fields["assignee"] = {"accountId": assignee_id}
        return {"fields": fields}