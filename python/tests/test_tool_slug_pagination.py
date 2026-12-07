"""``tools.get(tools=[...])`` must return every requested slug.

The ``GET /api/v3/tools`` endpoint pages its results (20 items by default) and
returns a ``next_cursor`` when more remain. A request for an explicit slug list
is not a search: the caller asked for those exact tools, so the SDK must not
silently drop the ones past the first page.
"""

import asyncio
import types
import typing as t
from unittest.mock import AsyncMock, Mock

import pytest

from composio.core.models._async_tools import AsyncTools
from composio.core.models.tools import Tools
from tests.conftest import mock_http_client

DEFAULT_PAGE_SIZE = 20


def _tool(slug: str) -> t.Dict[str, t.Any]:
    return {
        "slug": slug,
        "name": slug,
        "description": slug,
        "toolkit": {"slug": "GITHUB", "name": "GitHub", "logo": ""},
        "input_parameters": {"type": "object", "properties": {}},
        "output_parameters": {"type": "object", "properties": {}},
        "version": "20250101_00",
    }


class _FakeToolsEndpoint:
    """Emulates the paging behaviour of ``GET /api/v3/tools``."""

    def __init__(self) -> None:
        self.calls: t.List[t.Dict[str, t.Any]] = []

    def __call__(self, **params: t.Any) -> types.SimpleNamespace:
        self.calls.append(params)
        slugs = [s for s in str(params.get("tool_slugs", "")).split(",") if s]
        limit = params.get("limit")
        page_size = int(limit) if isinstance(limit, (int, float)) else DEFAULT_PAGE_SIZE
        cursor = params.get("cursor")
        start = int(cursor) if isinstance(cursor, str) else 0
        page = slugs[start : start + page_size]
        end = start + len(page)
        return types.SimpleNamespace(
            items=[_tool(slug) for slug in page],
            next_cursor=str(end) if end < len(slugs) else None,
        )


SLUGS = [f"GITHUB_TOOL_{i:02d}" for i in range(45)]


def test_get_raw_composio_tools_returns_every_requested_slug() -> None:
    client = mock_http_client()
    endpoint = _FakeToolsEndpoint()
    client.tools.list.side_effect = endpoint
    tools = Tools(client=client, provider=Mock())

    result = tools.get_raw_composio_tools(tools=SLUGS)

    assert [tool.slug for tool in result] == SLUGS


def test_get_raw_composio_tools_follows_cursor_when_server_caps_page() -> None:
    """Even if the server clamps the page size, the SDK keeps paging."""
    client = mock_http_client()
    endpoint = _FakeToolsEndpoint()

    def clamped(**params: t.Any) -> types.SimpleNamespace:
        params = {**params, "limit": 7}
        return endpoint(**params)

    client.tools.list.side_effect = clamped
    tools = Tools(client=client, provider=Mock())

    result = tools.get_raw_composio_tools(tools=SLUGS)

    assert [tool.slug for tool in result] == SLUGS
    assert len(endpoint.calls) == 7


def test_async_get_raw_composio_tools_returns_every_requested_slug() -> None:
    client = Mock()
    endpoint = _FakeToolsEndpoint()
    client.tools.list = AsyncMock(side_effect=endpoint)
    tools = AsyncTools(client=client, provider=Mock())

    result = asyncio.run(tools.get_raw_composio_tools(tools=SLUGS))

    assert [tool.slug for tool in result] == SLUGS


@pytest.mark.parametrize("count", [1, DEFAULT_PAGE_SIZE])
def test_small_slug_lists_use_a_single_request(count: int) -> None:
    client = mock_http_client()
    endpoint = _FakeToolsEndpoint()
    client.tools.list.side_effect = endpoint
    tools = Tools(client=client, provider=Mock())

    result = tools.get_raw_composio_tools(tools=SLUGS[:count])

    assert [tool.slug for tool in result] == SLUGS[:count]
    assert len(endpoint.calls) == 1


def test_repeated_cursor_does_not_loop_forever() -> None:
    client = mock_http_client()
    calls = []

    def stuck(**params: t.Any) -> types.SimpleNamespace:
        calls.append(params)
        return types.SimpleNamespace(
            items=[_tool(f"T_{len(calls)}")], next_cursor="same"
        )

    client.tools.list.side_effect = stuck
    tools = Tools(client=client, provider=Mock())

    result = tools.get_raw_composio_tools(tools=SLUGS)

    assert [tool.slug for tool in result] == ["T_1", "T_2"]
    assert len(calls) == 2
