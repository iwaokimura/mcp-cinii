"""Tests for the mcp-cinii MCP server tools."""

import json
import logging

import pytest
import respx
import httpx

from mcp_cinii.server import (
    CINII_API_BASE,
    CINII_ITEM_BASE,
    CiniiAPIError,
    get_cinii_item,
    search_cinii,
    search_cinii_researchers,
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


@pytest.mark.asyncio
async def test_search_cinii_sends_filters_and_sort():
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}articles").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii(
            resource_type="Article",
            title="深層学習",
            creator="佐藤",
            date_from="2020",
            date_until="202103",
            doi="10.1038/nature14539",
            issn="0028-0836",
            has_full_text=True,
            sort="citations",
        )

    params = route.calls.last.request.url.params
    assert params["title"] == "深層学習"
    assert params["creator"] == "佐藤"
    assert params["from"] == "2020"
    assert params["until"] == "202103"
    assert params["doi"] == "10.1038/nature14539"
    assert params["issn"] == "0028-0836"
    assert params["hasLinkToFullText"] == "true"
    assert params["sortorder"] == "10"
    assert "q" not in params


@pytest.mark.asyncio
async def test_search_cinii_omits_unused_filters():
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test", start=10000)

    params = route.calls.last.request.url.params
    assert set(params) - {"appid"} == {"q", "format", "count", "start", "lang", "sortorder"}
    assert params["sortorder"] == "4"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({}, "at least one"),
        ({"query": "  "}, "at least one"),
        ({"has_full_text": True}, "at least one"),
        ({"query": "a", "sort": "random"}, "invalid sort"),
        ({"query": "a", "start": 10001}, "at most 10000"),
        ({"query": "a", "date_from": "2020-01"}, "invalid date_from"),
        ({"query": "a", "date_until": "202013"}, "invalid date_until"),
        ({"date_from": "202104", "date_until": "202103"}, "is after"),
        ({"date_from": "2022", "date_until": "2021"}, "is after"),
        ({"doi": "10.1/x", "resource_type": "Book"}, "doi cannot be used"),
        ({"issn": "0028-0836", "resource_type": "Dissertation"}, "issn cannot be used"),
        (
            {"query": "a", "has_full_text": True, "resource_type": "Research Project"},
            "has_full_text cannot be used",
        ),
        ({"query": "a", "sort": "citations"}, "citations.* cannot be used"),
    ],
)
async def test_search_cinii_rejects_bad_arguments(kwargs, message):
    with respx.mock:  # no route: any request would fail the test
        with pytest.raises(ValueError, match=message):
            await search_cinii(**kwargs)


@pytest.mark.asyncio
async def test_search_cinii_accepts_month_within_same_year():
    with respx.mock:
        respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii(date_from="202104", date_until="2021")


# Trimmed from a real response to /opensearch/v2/researchers?name=湯川秀樹
# (2026-12-24).
SAMPLE_RESEARCHER_RESPONSE = {
    "@type": "channel",
    "opensearch:totalResults": 1,
    "opensearch:startIndex": 1,
    "opensearch:itemsPerPage": 1,
    "items": [
        {
            "@id": "https://cir.nii.ac.jp/crid/1030848083340253056",
            "@type": "item",
            "title": "湯川 秀樹",
            "dc:type": "Researcher",
            "dc:identifier": [{"@type": "cir:NRID", "@value": "1000000210584"}],
        }
    ],
}


@pytest.mark.asyncio
async def test_search_researchers_uses_v2_and_passes_params(monkeypatch):
    monkeypatch.setenv("CINII_APP_ID", "test-app-id")
    with respx.mock:
        route = respx.get(f"{CINII_API_BASE}v2/researchers").mock(
            return_value=httpx.Response(200, json=SAMPLE_RESEARCHER_RESPONSE)
        )
        result = await search_cinii_researchers(
            name="湯川秀樹", affiliation="京都大学", query="物理", sort="products", count=999
        )

    assert json.loads(result)["items"][0]["title"] == "湯川 秀樹"
    assert dict(route.calls.last.request.url.params) == {
        "name": "湯川秀樹",
        "affiliation": "京都大学",
        "q": "物理",
        "format": "json",
        "count": "200",
        "start": "1",
        "lang": "ja",
        "sortorder": "30",
        "appid": "test-app-id",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({}, "at least one"),
        ({"name": " "}, "at least one"),
        ({"name": "a", "sort": "citations"}, "invalid sort"),
        ({"name": "a", "start": 10001}, "at most 10000"),
    ],
)
async def test_search_researchers_rejects_bad_arguments(kwargs, message):
    with respx.mock:  # no route: any request would fail the test
        with pytest.raises(ValueError, match=message):
            await search_cinii_researchers(**kwargs)


@pytest.mark.asyncio
async def test_appid_is_not_logged(monkeypatch, caplog):
    monkeypatch.setenv("CINII_APP_ID", "test-app-id")
    caplog.set_level(logging.DEBUG)
    with respx.mock:
        respx.get(f"{CINII_API_BASE}all").mock(
            return_value=httpx.Response(200, json=SAMPLE_SEARCH_RESPONSE)
        )
        await search_cinii("test")
    assert "test-app-id" not in caplog.text
