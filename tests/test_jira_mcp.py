"""Tests for mcp.jira_mcp module."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

from mcp.jira_mcp import JiraMCP, JiraMCPAPIError, JiraMCPConfigError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

JIRA_DEFAULTS = {
    "domain": "https://test.atlassian.net",
    "email": "user@test.com",
    "token": "fake-jira-token",
}


@pytest.fixture()
def jira_mcp():
    """Return a JiraMCP instance with fake credentials."""
    return JiraMCP(**JIRA_DEFAULTS)


# ---------------------------------------------------------------------------
# __init__ tests
# ---------------------------------------------------------------------------

class TestJiraMCPInit:

    def test_init_with_explicit_params(self):
        mcp = JiraMCP(**JIRA_DEFAULTS, project_key="PROJ")
        assert mcp.domain == "https://test.atlassian.net"
        assert mcp.email == "user@test.com"
        assert mcp.project_key == "PROJ"

    def test_init_strips_trailing_slash(self):
        mcp = JiraMCP(domain="https://test.atlassian.net/", email="a@b.c", token="t")
        assert mcp.domain == "https://test.atlassian.net"

    def test_init_with_env_vars(self):
        env = {
            "JIRA_DOMAIN": "https://env.atlassian.net",
            "JIRA_EMAIL": "env@test.com",
            "JIRA_API_TOKEN": "env-token",
            "JIRA_PROJECT_KEY": "ENV",
        }
        with patch.dict(os.environ, env):
            mcp = JiraMCP()
            assert mcp.domain == "https://env.atlassian.net"
            assert mcp.email == "env@test.com"
            assert mcp.project_key == "ENV"

    def test_init_default_project_key(self):
        mcp = JiraMCP(**JIRA_DEFAULTS)
        assert mcp.project_key == "CMS"

    def test_init_missing_domain_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(JiraMCPConfigError, match="JIRA_DOMAIN"):
                JiraMCP(email="a@b.c", token="t")

    def test_init_missing_email_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(JiraMCPConfigError, match="JIRA_EMAIL"):
                JiraMCP(domain="https://x.atlassian.net", token="t")

    def test_init_missing_token_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(JiraMCPConfigError, match="JIRA_API_TOKEN"):
                JiraMCP(domain="https://x.atlassian.net", email="a@b.c")

    def test_init_missing_multiple_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(JiraMCPConfigError, match="JIRA_DOMAIN.*JIRA_EMAIL.*JIRA_API_TOKEN"):
                JiraMCP()


# ---------------------------------------------------------------------------
# create_task tests
# ---------------------------------------------------------------------------

class TestCreateTask:

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_success(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"key": "CMS-1"}
        mock_post.return_value = mock_resp

        key = jira_mcp.create_task("Test summary", "Test description")

        assert key == "CMS-1"
        mock_post.assert_called_once()
        call_kwargs = mock_post.call_args
        assert "rest/api/3/issue" in call_kwargs[0][0]

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_sends_correct_payload(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"key": "CMS-2"}
        mock_post.return_value = mock_resp

        jira_mcp.create_task("My summary", "My desc")

        payload = mock_post.call_args[1]["json"]
        fields = payload["fields"]
        assert fields["project"]["key"] == "CMS"
        assert fields["summary"] == "My summary"
        assert fields["issuetype"]["name"] == "Task"

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_with_labels(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"key": "CMS-3"}
        mock_post.return_value = mock_resp

        jira_mcp.create_task("S", "D", labels=["bug", "urgent"])

        payload = mock_post.call_args[1]["json"]
        assert payload["fields"]["labels"] == ["bug", "urgent"]

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_with_assignee(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"key": "CMS-4"}
        mock_post.return_value = mock_resp

        jira_mcp.create_task("S", "D", assignee_id="abc123")

        payload = mock_post.call_args[1]["json"]
        assert payload["fields"]["assignee"]["accountId"] == "abc123"

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_custom_issue_type(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"key": "CMS-5"}
        mock_post.return_value = mock_resp

        jira_mcp.create_task("S", "D", issue_type="Bug")

        payload = mock_post.call_args[1]["json"]
        assert payload["fields"]["issuetype"]["name"] == "Bug"

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_api_error_raises(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 400
        mock_resp.text = '{"errors":{"summary":"is required"}}'
        mock_post.return_value = mock_resp

        with pytest.raises(JiraMCPAPIError, match="400"):
            jira_mcp.create_task("", "desc")

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_auth_error_raises(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.text = "Unauthorized"
        mock_post.return_value = mock_resp

        with pytest.raises(JiraMCPAPIError) as exc_info:
            jira_mcp.create_task("S", "D")
        assert exc_info.value.status_code == 401

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_uses_timeout(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"key": "CMS-6"}
        mock_post.return_value = mock_resp

        jira_mcp.create_task("S", "D")

        assert mock_post.call_args[1]["timeout"] == 30

    @patch("mcp.jira_mcp.requests.post")
    def test_create_task_uses_basic_auth(self, mock_post, jira_mcp):
        mock_resp = MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"key": "CMS-7"}
        mock_post.return_value = mock_resp

        jira_mcp.create_task("S", "D")

        auth = mock_post.call_args[1]["auth"]
        assert auth.username == "user@test.com"
        assert auth.password == "fake-jira-token"


# ---------------------------------------------------------------------------
# _build_payload tests
# ---------------------------------------------------------------------------

class TestBuildPayload:

    def test_basic_payload(self, jira_mcp):
        payload = jira_mcp._build_payload("Title", "Body")
        fields = payload["fields"]
        assert fields["summary"] == "Title"
        assert fields["issuetype"]["name"] == "Task"
        assert "labels" not in fields
        assert "assignee" not in fields

    def test_payload_with_all_options(self, jira_mcp):
        payload = jira_mcp._build_payload(
            "Title", "Body",
            issue_type="Story",
            labels=["frontend"],
            assignee_id="user123",
        )
        fields = payload["fields"]
        assert fields["issuetype"]["name"] == "Story"
        assert fields["labels"] == ["frontend"]
        assert fields["assignee"]["accountId"] == "user123"

    def test_payload_description_format(self, jira_mcp):
        payload = jira_mcp._build_payload("T", "Hello world")
        desc = payload["fields"]["description"]
        assert desc["type"] == "doc"
        assert desc["version"] == 1
        text_node = desc["content"][0]["content"][0]
        assert text_node["text"] == "Hello world"
        assert text_node["type"] == "text"
