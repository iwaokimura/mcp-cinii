"""Tests for the mcp-cinii MCP server tools."""

import json

import pytest
import respx
import httpx

from mcp_cinii.server import search_cinii, get_cinii_item, CINII_API_BASE, CINII_ITEM_BASE


SAMPLE_SEARCH_RESPONSE = {
    "@context": "https://cir.nii.ac.jp/schema/opensearch/context",
    "@id": "https://cir.nii.ac.jp/opensearch/",
    "opensearch:totalResults": "2",
    "opensearch:startIndex": "1",
    "opensearch:itemsPerPage": "20",
    "@graph": [
        {
            "@id": "https://cir.nii.ac.jp/1390282680310349696",
            "dc:title": "機械学習入門",
            "dc:creator": ["著者A"],
            "dc:date": "2023",
        },
        {
            "@id": "https://cir.nii.ac.jp/1390282680310349697",
            "dc:title": "Deep Learning",
            "dc:creator": ["著者B"],
            "dc:date": "2022",
        },
    ],
}

SAMPLE_ITEM_RESPONSE = {
    "@context": "https://cir.nii.ac.jp/schema/item/context",
    "@id": "https://cir.nii.ac.jp/1390282680310349696",
    "dc:title": "機械学習入門",
    "dc:creator": ["著者A"],
    "dc:date": "2023",
    "dc:description": "機械学習の基礎を解説する入門書。",
}


@pytest.mark.asyncio
async def test_search_cinii_returns_json():
    with respx.mock:
        respx.get(CINII_API_BASE).mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        result = await search_cinii("機械学習")

    data = json.loads(result)
    assert "opensearch:totalResults" in data
    assert data["opensearch:totalResults"] == "2"
    assert len(data["@graph"]) == 2


@pytest.mark.asyncio
async def test_search_cinii_passes_query_params():
    with respx.mock:
        route = respx.get(CINII_API_BASE).mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("機械学習", count=5, start=3, lang="en", resource_type="Article")

    request = route.calls.last.request
    assert request.url.params["q"] == "機械学習"
    assert request.url.params["count"] == "5"
    assert request.url.params["start"] == "3"
    assert request.url.params["lang"] == "en"
    assert request.url.params["type"] == "Article"
    assert request.url.params["format"] == "json"


@pytest.mark.asyncio
async def test_search_cinii_clamps_count():
    with respx.mock:
        route = respx.get(CINII_API_BASE).mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test", count=999)

    request = route.calls.last.request
    assert request.url.params["count"] == "200"


@pytest.mark.asyncio
async def test_search_cinii_no_resource_type_omits_type_param():
    with respx.mock:
        route = respx.get(CINII_API_BASE).mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test", resource_type="")

    request = route.calls.last.request
    assert "type" not in request.url.params


@pytest.mark.asyncio
async def test_get_cinii_item_returns_json():
    item_id = "1390282680310349696"
    url = f"{CINII_ITEM_BASE}{item_id}"
    with respx.mock:
        respx.get(url).mock(
            return_value=httpx.Response(200, json=SAMPLE_ITEM_RESPONSE)
        )
        result = await get_cinii_item(item_id)

    data = json.loads(result)
    assert data["dc:title"] == "機械学習入門"
    assert data["@id"] == f"https://cir.nii.ac.jp/{item_id}"


@pytest.mark.asyncio
async def test_get_cinii_item_passes_params():
    item_id = "1390282680310349696"
    url = f"{CINII_ITEM_BASE}{item_id}"
    with respx.mock:
        route = respx.get(url).mock(
            return_value=httpx.Response(200, json=SAMPLE_ITEM_RESPONSE)
        )
        await get_cinii_item(item_id, lang="en")

    request = route.calls.last.request
    assert request.url.params["format"] == "json"
    assert request.url.params["lang"] == "en"


@pytest.mark.asyncio
async def test_search_cinii_includes_appid_when_set(monkeypatch):
    monkeypatch.setenv("CINII_APP_ID", "test-app-id")
    with respx.mock:
        route = respx.get(CINII_API_BASE).mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test")

    request = route.calls.last.request
    assert request.url.params["appid"] == "test-app-id"


@pytest.mark.asyncio
async def test_search_cinii_omits_appid_when_not_set(monkeypatch):
    monkeypatch.delenv("CINII_APP_ID", raising=False)
    with respx.mock:
        route = respx.get(CINII_API_BASE).mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test")

    request = route.calls.last.request
    assert "appid" not in request.url.params


@pytest.mark.asyncio
async def test_get_cinii_item_includes_appid_when_set(monkeypatch):
    monkeypatch.setenv("CINII_APP_ID", "test-app-id")
    item_id = "1390282680310349696"
    url = f"{CINII_ITEM_BASE}{item_id}"
    with respx.mock:
        route = respx.get(url).mock(
            return_value=httpx.Response(200, json=SAMPLE_ITEM_RESPONSE)
        )
        await get_cinii_item(item_id)

    request = route.calls.last.request
    assert request.url.params["appid"] == "test-app-id"


@pytest.mark.asyncio
async def test_get_cinii_item_omits_appid_when_not_set(monkeypatch):
    monkeypatch.delenv("CINII_APP_ID", raising=False)
    item_id = "1390282680310349696"
    url = f"{CINII_ITEM_BASE}{item_id}"
    with respx.mock:
        route = respx.get(url).mock(
            return_value=httpx.Response(200, json=SAMPLE_ITEM_RESPONSE)
        )
        await get_cinii_item(item_id)

    request = route.calls.last.request
    assert "appid" not in request.url.params


@pytest.mark.asyncio
async def test_search_cinii_http_error_propagates():
    with respx.mock:
        respx.get(CINII_API_BASE).mock(
            return_value=httpx.Response(500)
        )
        with pytest.raises(httpx.HTTPStatusError):
            await search_cinii("test")


@pytest.mark.asyncio
async def test_get_cinii_item_http_error_propagates():
    item_id = "nonexistent"
    url = f"{CINII_ITEM_BASE}{item_id}"
    with respx.mock:
        respx.get(url).mock(return_value=httpx.Response(404))
        with pytest.raises(httpx.HTTPStatusError):
            await get_cinii_item(item_id)
