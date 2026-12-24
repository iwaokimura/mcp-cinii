"""Tests for the mcp-cinii MCP server tools."""

import json

import pytest
import respx
import httpx

from mcp_cinii.server import (
    CINII_API_BASE,
    CINII_ITEM_BASE,
    CiniiAPIError,
    get_cinii_item,
    search_cinii,
)


# Trimmed from a real response to /opensearch/all?q=機械学習&format=json&count=2
# (2026-12-24).
SAMPLE_SEARCH_RESPONSE = {
    "@context": {
        "@vocab": "http://purl.org/rss/1.0/",
        "dc": "http://purl.org/dc/elements/1.1/",
        "prism": "http://prismstandard.org/namespaces/basic/2.0/",
        "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
        "@language": "ja",
    },
    "@id": "https://cir.nii.ac.jp/opensearch/all?q=%E6%A9%9F%E6%A2%B0%E5%AD%A6%E7%BF%92&format=json&count=2",
    "@type": "channel",
    "title": "CiNii Research all - 機械学習 json 2",
    "dc:date": "2026-12-24T18:37:43.605+09:00",
    "opensearch:totalResults": 29916,
    "opensearch:startIndex": 1,
    "opensearch:itemsPerPage": 2,
    "items": [
        {
            "@id": "https://cir.nii.ac.jp/crid/1971993809790115224",
            "@type": "item",
            "title": "「Teachable Machine」による機械学習",
            "rdfs:seeAlso": {
                "@id": "https://cir.nii.ac.jp/crid/1971993809790115224.json"
            },
            "dc:creator": ["豊田, 陽介"],
            "dc:publisher": "工学社",
            "dc:type": "Book",
            "prism:publicationDate": "2022",
        },
        {
            "@id": "https://cir.nii.ac.jp/crid/1520572359413306112",
            "@type": "item",
            "title": "機械学習技術の基礎と応用",
            "rdfs:seeAlso": {
                "@id": "https://cir.nii.ac.jp/crid/1520572359413306112.json"
            },
            "dc:creator": ["実応用を指向する機械学習技術調査専門委員会"],
            "dc:type": "Article",
            "prism:publicationName": "電気学会技術報告",
            "prism:publicationDate": "2013-01",
        },
    ],
}

# Not a captured response: the item endpoint was behind a WAF challenge when this
# was written. Built from the documented format
# (https://support.nii.ac.jp/ja/cir/r_json); replace with real data when possible.
SAMPLE_ITEM_RESPONSE = {
    "@context": {
        "@vocab": "https://cir.nii.ac.jp/schema/1.0/",
        "dc": "http://purl.org/dc/elements/1.1/",
        "foaf": "http://xmlns.com/foaf/0.1/",
    },
    "@id": "https://cir.nii.ac.jp/crid/1971993809790115224",
    "@type": "Book",
    "dc:title": [{"@value": "「Teachable Machine」による機械学習"}],
    "creator": [{"foaf:name": [{"@value": "豊田, 陽介"}]}],
}


@pytest.mark.asyncio
async def test_search_cinii_returns_json():
    with respx.mock:
        respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        result = await search_cinii("機械学習")

    data = json.loads(result)
    assert data["opensearch:totalResults"] == 29916
    assert len(data["items"]) == 2
    assert data["items"][0]["title"] == "「Teachable Machine」による機械学習"


@pytest.mark.asyncio
async def test_search_cinii_passes_query_params():
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}articles").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("機械学習", count=5, start=3, lang="en", resource_type="Article")

    request = route.calls.last.request
    assert request.url.path == "/opensearch/articles"
    assert request.url.params["q"] == "機械学習"
    assert request.url.params["count"] == "5"
    assert request.url.params["start"] == "3"
    assert request.url.params["lang"] == "en"
    assert request.url.params["format"] == "json"


@pytest.mark.asyncio
async def test_search_cinii_clamps_count():
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test", count=999)

    request = route.calls.last.request
    assert request.url.params["count"] == "200"


@pytest.mark.asyncio
async def test_search_cinii_default_resource_type_uses_all_segment():
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test", resource_type="")

    request = route.calls.last.request
    assert request.url.path == "/opensearch/all"


@pytest.mark.asyncio
async def test_search_cinii_rejects_invalid_resource_type():
    with pytest.raises(ValueError):
        await search_cinii("test", resource_type="Nonsense")


@pytest.mark.asyncio
async def test_get_cinii_item_returns_json():
    item_id = "1971993809790115224"
    url = f"{CINII_ITEM_BASE}{item_id}.json"
    with respx.mock:
        respx.get(url).mock(
            return_value=httpx.Response(200, json=SAMPLE_ITEM_RESPONSE)
        )
        result = await get_cinii_item(item_id)

    data = json.loads(result)
    assert data["dc:title"][0]["@value"] == "「Teachable Machine」による機械学習"
    assert data["@id"] == f"https://cir.nii.ac.jp/crid/{item_id}"


@pytest.mark.asyncio
async def test_get_cinii_item_passes_params():
    item_id = "1971993809790115224"
    url = f"{CINII_ITEM_BASE}{item_id}.json"
    with respx.mock:
        route = respx.get(url).mock(
            return_value=httpx.Response(200, json=SAMPLE_ITEM_RESPONSE)
        )
        await get_cinii_item(item_id, lang="en")

    request = route.calls.last.request
    assert request.url.path == f"/crid/{item_id}.json"
    assert request.url.params["lang"] == "en"


@pytest.mark.asyncio
async def test_search_cinii_includes_appid_when_set(monkeypatch):
    monkeypatch.setenv("CINII_APP_ID", "test-app-id")
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test")

    request = route.calls.last.request
    assert request.url.params["appid"] == "test-app-id"


@pytest.mark.asyncio
async def test_search_cinii_omits_appid_when_not_set(monkeypatch):
    monkeypatch.delenv("CINII_APP_ID", raising=False)
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test")

    request = route.calls.last.request
    assert "appid" not in request.url.params


@pytest.mark.asyncio
async def test_get_cinii_item_includes_appid_when_set(monkeypatch):
    monkeypatch.setenv("CINII_APP_ID", "test-app-id")
    item_id = "1971993809790115224"
    url = f"{CINII_ITEM_BASE}{item_id}.json"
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
    item_id = "1971993809790115224"
    url = f"{CINII_ITEM_BASE}{item_id}.json"
    with respx.mock:
        route = respx.get(url).mock(
            return_value=httpx.Response(200, json=SAMPLE_ITEM_RESPONSE)
        )
        await get_cinii_item(item_id)

    request = route.calls.last.request
    assert "appid" not in request.url.params


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [404, 429, 500, 503])
async def test_http_errors_raise_without_leaking_appid(monkeypatch, status):
    monkeypatch.setenv("CINII_APP_ID", "test-app-id")
    with respx.mock:
        respx.get(f"{CINII_API_BASE}all").mock(return_value=httpx.Response(status))
        with pytest.raises(CiniiAPIError, match=f"HTTP {status}") as excinfo:
            await search_cinii("test")
    assert "test-app-id" not in str(excinfo.value)


@pytest.mark.asyncio
async def test_get_cinii_item_reports_waf_challenge():
    # Status, headers and empty body as observed on 2026-12-24.
    item_id = "1390006432294648704"
    with respx.mock:
        respx.get(f"{CINII_ITEM_BASE}{item_id}.json").mock(
            return_value=httpx.Response(
                202,
                headers={
                    "x-amzn-waf-action": "challenge",
                    "content-type": "text/html; charset=UTF-8",
                },
            )
        )
        with pytest.raises(CiniiAPIError, match="bot protection"):
            await get_cinii_item(item_id)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("appid", "hint"),
    [("test-app-id", "valid application ID"), (None, "CINII_APP_ID is not set")],
)
async def test_search_cinii_explains_403(monkeypatch, appid, hint):
    if appid:
        monkeypatch.setenv("CINII_APP_ID", appid)
    else:
        monkeypatch.delenv("CINII_APP_ID", raising=False)
    with respx.mock:
        respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(403, html="<!doctype html><html></html>")
        )
        with pytest.raises(CiniiAPIError, match=hint) as excinfo:
            await search_cinii("test")
    assert "test-app-id" not in str(excinfo.value)


@pytest.mark.asyncio
async def test_non_json_success_response_raises():
    with respx.mock:
        respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, html="<html></html>")
        )
        with pytest.raises(CiniiAPIError, match="non-JSON"):
            await search_cinii("test")
