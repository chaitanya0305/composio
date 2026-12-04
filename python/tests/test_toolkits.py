"""Tests for ``composio.toolkits`` (get_many, changelog, scopes, authorize)."""

import asyncio
from unittest.mock import Mock

import httpx
import pytest
from composio_client import ProjectAuth, omit

from composio.client import HttpClient
from composio.client._async import AsyncHttpClient
from composio.core.models._async_resources import AsyncToolkits
from composio.core.models.toolkits import Toolkits
from tests.conftest import mock_http_client


@pytest.fixture
def mock_client() -> Mock:
    client = mock_http_client()
    client.toolkits = Mock()
    client.connected_accounts = Mock()
    return client


@pytest.fixture
def toolkits(mock_client: Mock) -> Toolkits:
    return Toolkits(client=mock_client)


class TestToolkitsGetMany:
    def test_get_many_by_slugs(self, toolkits, mock_client):
        mock_client.toolkits.retrieve_multi.return_value = Mock(items=["gh", "sl"])

        result = toolkits.get_many(("github", "slack"))

        assert result == ["gh", "sl"]
        mock_client.toolkits.retrieve_multi.assert_called_once_with(
            toolkits=["github", "slack"],
            category=omit,
            managed_by=omit,
            sort_by=omit,
            limit=omit,
            cursor=omit,
        )

    def test_get_many_forwards_filters(self, toolkits, mock_client):
        toolkits.get_many(
            ["github"],
            category="developer-tools",
            managed_by="composio",
            sort_by="usage",
            limit=10,
            cursor="c1",
        )

        mock_client.toolkits.retrieve_multi.assert_called_once_with(
            toolkits=["github"],
            category="developer-tools",
            managed_by="composio",
            sort_by="usage",
            limit=10,
            cursor="c1",
        )


class TestToolkitsChangelog:
    def test_changelog(self, toolkits, mock_client):
        mock_client.toolkits.retrieve_changelog.return_value = "changelog"

        assert toolkits.changelog() == "changelog"
        mock_client.toolkits.retrieve_changelog.assert_called_once_with()


class TestToolkitsScopes:
    def test_recommend_scopes_passes_params_through(self, toolkits, mock_client):
        mock_client.toolkits.recommend_scopes.return_value = "recommendation"

        result = toolkits.recommend_scopes(
            "gmail",
            tools=["GMAIL_SEND_EMAIL"],
            auth_scheme="OAUTH2",
            grant_context={"account_type": "Google Workspace"},
            available_scopes=["openid"],
        )

        assert result == "recommendation"
        mock_client.toolkits.recommend_scopes.assert_called_once_with(
            "gmail",
            tools=["GMAIL_SEND_EMAIL"],
            auth_scheme="OAUTH2",
            grant_context={"account_type": "Google Workspace"},
            available_scopes=["openid"],
        )

    def test_list_grant_contexts_passes_params_through(self, toolkits, mock_client):
        mock_client.toolkits.retrieve_scopes_grant_context.return_value = "contexts"

        result = toolkits.list_grant_contexts(
            "gmail", auth_scheme="OAUTH2", toolkit_version="20250909_00"
        )

        assert result == "contexts"
        mock_client.toolkits.retrieve_scopes_grant_context.assert_called_once_with(
            "gmail", auth_scheme="OAUTH2", toolkit_version="20250909_00"
        )

    def test_list_grant_contexts_without_params(self, toolkits, mock_client):
        toolkits.list_grant_contexts("gmail")

        mock_client.toolkits.retrieve_scopes_grant_context.assert_called_once_with(
            "gmail"
        )


def _authorize_transport(requests: list):
    """Backend stub for ``toolkits.authorize``.

    ``POST /connected_accounts`` answers the way the API does for a
    Composio-managed OAuth auth config once the legacy endpoint is retired.
    """

    def respond(request: httpx.Request) -> httpx.Response:
        path = request.url.path.split("/api/", 1)[-1].split("/", 1)[-1]
        requests.append(f"{request.method} /{path}")
        if request.method == "GET" and path == "auth_configs":
            return httpx.Response(
                200,
                json={
                    "items": [{"id": "ac_managed", "created_at": "2026-01-01"}],
                    "next_cursor": None,
                    "total_pages": 1,
                    "current_page": 1,
                    "total_items": 1,
                },
            )
        if request.method == "GET" and path == "connected_accounts":
            return httpx.Response(
                200,
                json={
                    "items": [],
                    "next_cursor": None,
                    "total_pages": 0,
                    "current_page": 1,
                    "total_items": 0,
                },
            )
        if request.method == "POST" and path == "connected_accounts":
            return httpx.Response(
                400,
                json={
                    "error": {
                        "message": "This endpoint is no longer supported for "
                        "Composio-managed OAuth. Use "
                        "/api/v3/connected_accounts/link instead.",
                        "status": 400,
                    }
                },
            )
        if request.method == "POST" and path == "connected_accounts/link":
            return httpx.Response(
                201,
                json={
                    "link_token": "lt_1",
                    "redirect_url": "https://connect.composio.dev/link/lt_1",
                    "expires_at": "2026-12-05T00:10:00Z",
                    "connected_account_id": "ca_new",
                },
            )
        return httpx.Response(404, json={"error": {"message": path}})

    return respond


class TestToolkitsAuthorize:
    def test_authorize_uses_connect_link(self):
        requests: list = []
        client = HttpClient(
            provider="test",
            auth=ProjectAuth("test-key"),
            base_url="https://backend.invalid",
            http_client=httpx.Client(
                transport=httpx.MockTransport(_authorize_transport(requests))
            ),
            max_retries=0,
        )
        with client:
            request = Toolkits(client=client).authorize(
                user_id="user_1", toolkit="github"
            )

        assert request.id == "ca_new"
        assert request.status == "INITIATED"
        assert request.redirect_url == "https://connect.composio.dev/link/lt_1"
        assert "POST /connected_accounts" not in requests
        assert requests[-1] == "POST /connected_accounts/link"

    def test_async_authorize_uses_connect_link(self):
        requests: list = []

        async def exercise():
            http = httpx.AsyncClient(
                transport=httpx.MockTransport(_authorize_transport(requests))
            )
            async with AsyncHttpClient(
                provider="test",
                auth=ProjectAuth("test-key"),
                base_url="https://backend.invalid",
                http_client=http,
                max_retries=0,
            ) as client:
                return await AsyncToolkits(client).authorize(
                    user_id="user_1", toolkit="github"
                )

        request = asyncio.run(exercise())

        assert request.id == "ca_new"
        assert request.status == "INITIATED"
        assert request.redirect_url == "https://connect.composio.dev/link/lt_1"
        assert "POST /connected_accounts" not in requests
        assert requests[-1] == "POST /connected_accounts/link"
