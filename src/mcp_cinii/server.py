"""MCP server for CiNii Research API (JSON-LD format)."""

import json
import logging
import os
import re
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("mcp-cinii")

# httpx logs every request URL at INFO level, which would write the user's
# appid to stderr.
logging.getLogger("httpx").setLevel(logging.WARNING)

CINII_API_BASE = "https://cir.nii.ac.jp/opensearch/"
CINII_ITEM_BASE = "https://cir.nii.ac.jp/crid/"

# CiNii Research's OpenSearch API takes the resource type as a path segment
# (e.g. "https://cir.nii.ac.jp/opensearch/articles"), not a query parameter.
_RESOURCE_TYPE_SEGMENTS: dict[str, str] = {
    "": "all",
    "Article": "articles",
    "Book": "books",
    "Dissertation": "dissertations",
    "Data": "data",
    "Research Project": "projects",
}

_SORT_ORDERS: dict[str, str] = {
    "relevance": "4",
    "newest": "0",
    "oldest": "1",
    "citations": "10",
}

_RESEARCHER_SORT_ORDERS: dict[str, str] = {
    "relevance": "4",
    "name": "5",
    "projects": "20",
    "products": "30",
}

# Resource types each option works with, for options that not every type
# supports (https://support.nii.ac.jp/ja/cir/r_opensearch). The API does not
# report unsupported combinations: it ignores the option or finds nothing.
_SUPPORTED_TYPES: dict[str, tuple[str, ...]] = {
    "doi": ("", "Article", "Dissertation", "Data"),
    "issn": ("", "Article", "Book", "Data"),
    "has_full_text": ("", "Article", "Book", "Dissertation", "Data"),
    'sort="citations"': ("Article",),
}

# Only the first 10000 results can be retrieved. Beyond that the API returns
# zero results, not an error.
_MAX_START = 10000


class CiniiAPIError(RuntimeError):
    """CiNii Research did not return a usable JSON response."""


async def _get_json(url: str, params: dict[str, Any]) -> Any:
    """GET ``url`` and return the decoded JSON body.

    Error messages never include the request URL, because its query string
    may carry the user's appid.

    Raises:
        CiniiAPIError: If the response is anything other than HTTP 200 with a
            JSON body.
    """
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(url, params=params)
    status = response.status_code

    # AWS WAF answers with an empty "202 Accepted" that only a browser can
    # resolve, so this must not be mistaken for success.
    if response.headers.get("x-amzn-waf-action") or status == 202:
        raise CiniiAPIError(
            f"CiNii Research blocked this automated request (HTTP {status}, bot "
            "protection challenge) and returned no data. This is a restriction on "
            "the CiNii side; retrying or changing CINII_APP_ID is unlikely to help."
        )
    if status == 403:
        if "appid" in params:
            hint = "Check that CINII_APP_ID is a valid application ID."
        else:
            hint = "CINII_APP_ID is not set; CiNii Research requires an application ID."
        raise CiniiAPIError(f"CiNii Research refused the request (HTTP 403). {hint}")
    if status == 404:
        raise CiniiAPIError("CiNii Research found nothing at this address (HTTP 404).")
    if status != 200:
        raise CiniiAPIError(f"CiNii Research returned an unexpected HTTP {status}.")
    try:
        return response.json()
    except ValueError:
        content_type = response.headers.get("content-type", "unknown")
        raise CiniiAPIError(
            f"CiNii Research returned a non-JSON response (content type: {content_type})."
        ) from None


async def _search(
    segment: str,
    conditions: dict[str, str],
    sortorder: str,
    count: int,
    start: int,
    lang: str,
    extra: dict[str, str] | None = None,
) -> str:
    """Run an OpenSearch request and return the response as formatted JSON."""
    if start > _MAX_START:
        raise ValueError(
            f"start must be at most {_MAX_START}; narrow the search instead"
        )
    params: dict[str, Any] = {
        **conditions,
        **(extra or {}),
        "format": "json",
        "count": max(1, min(count, 200)),
        "start": max(1, start),
        "lang": lang,
        "sortorder": sortorder,
    }
    appid = os.environ.get("CINII_APP_ID")
    if appid:
        params["appid"] = appid
    data = await _get_json(f"{CINII_API_BASE}{segment}", params)
    return json.dumps(data, ensure_ascii=False, indent=2)


def _sort_order(sort: str, orders: dict[str, str]) -> str:
    if sort not in orders:
        valid = ", ".join(repr(k) for k in orders)
        raise ValueError(f"invalid sort {sort!r}; must be one of {valid}")
    return orders[sort]


def _check_supported(option: str, resource_type: str) -> None:
    supported = _SUPPORTED_TYPES[option]
    if resource_type not in supported:
        valid = ", ".join(repr(t) for t in supported)
        raise ValueError(
            f"{option} cannot be used with resource_type {resource_type!r}; "
            f"it works with {valid}"
        )


def _check_dates(date_from: str, date_until: str) -> None:
    for name, value in (("date_from", date_from), ("date_until", date_until)):
        if value and not re.fullmatch(r"[0-9]{4}(0[1-9]|1[0-2])?", value):
            raise ValueError(f"invalid {name} {value!r}; use YYYY or YYYYMM")
    if date_from and date_until:
        if date_from.ljust(6, "0") > date_until.ljust(6, "9"):
            raise ValueError(f"date_from {date_from} is after date_until {date_until}")


@mcp.tool()
async def search_cinii(
    query: str = "",
    count: int = 20,
    start: int = 1,
    lang: str = "ja",
    resource_type: str = "",
    title: str = "",
    creator: str = "",
    date_from: str = "",
    date_until: str = "",
    doi: str = "",
    issn: str = "",
    has_full_text: bool = False,
    sort: str = "relevance",
) -> str:
    """Search CiNii Research for academic articles, books, grants, and data.

    Give at least one of query, title, creator, date_from, date_until, doi or
    issn. All given conditions must match.

    Args:
        query: Search keywords (e.g. "機械学習" or "machine learning").
        count: Number of results to return (1–200, default 20).
        start: 1-based result offset for pagination (default 1). Only the first
            10000 results can be retrieved.
        lang: Response language, "ja" (Japanese) or "en" (English). Default "ja".
        resource_type: Filter by resource type.  One of "Article", "Book",
            "Dissertation", "Data", "Research Project", or "" (all types).
        title: Words in the title.
        creator: Name of an author or researcher.
        date_from: Earliest publication, degree or project date, as YYYY or YYYYMM.
        date_until: Latest date, as YYYY or YYYYMM.
        doi: DOI, e.g. "10.1038/nature14539". Not for "Book" or "Research Project".
        issn: ISSN, e.g. "0028-0836". Not for "Dissertation" or "Research Project".
        has_full_text: If true, only items with a link to the full text. Not for
            "Research Project".
        sort: "relevance" (default), "newest", "oldest", or "citations" (most
            cited first; only for resource_type "Article").

    Returns:
        JSON-LD response from CiNii Research as a formatted JSON string.
    """
    try:
        segment = _RESOURCE_TYPE_SEGMENTS[resource_type]
    except KeyError:
        valid = ", ".join(repr(k) for k in _RESOURCE_TYPE_SEGMENTS if k)
        raise ValueError(
            f"invalid resource_type {resource_type!r}; must be one of {valid} or \"\""
        ) from None
    sortorder = _sort_order(sort, _SORT_ORDERS)

    conditions = {
        "q": query.strip(),
        "title": title.strip(),
        "creator": creator.strip(),
        "from": date_from.strip(),
        "until": date_until.strip(),
        "doi": doi.strip(),
        "issn": issn.strip(),
    }
    conditions = {k: v for k, v in conditions.items() if v}
    if not conditions:
        raise ValueError(
            "give at least one of query, title, creator, date_from, date_until, "
            "doi or issn"
        )
    _check_dates(conditions.get("from", ""), conditions.get("until", ""))
    for option in ("doi", "issn"):
        if option in conditions:
            _check_supported(option, resource_type)

    extra = {}
    if has_full_text:
        _check_supported("has_full_text", resource_type)
        extra["hasLinkToFullText"] = "true"
    if sort == "citations":
        _check_supported('sort="citations"', resource_type)
    return await _search(segment, conditions, sortorder, count, start, lang, extra)


@mcp.tool()
async def search_cinii_researchers(
    name: str = "",
    affiliation: str = "",
    query: str = "",
    count: int = 20,
    start: int = 1,
    lang: str = "ja",
    sort: str = "relevance",
) -> str:
    """Search CiNii Research for researchers.

    Give at least one of name, affiliation or query. All given conditions must
    match. Each result has the researcher's name, an affiliation and
    identifiers such as NRID, KAKEN researcher number and researchmap URL.

    Args:
        name: Researcher name (e.g. "湯川秀樹").
        affiliation: Institution name (e.g. "東京大学"). Results can include people
            whose listed affiliation is now a different one.
        query: Search keywords, such as a research topic.
        count: Number of results to return (1–200, default 20).
        start: 1-based result offset for pagination (default 1). Only the first
            10000 results can be retrieved.
        lang: Response language, "ja" (Japanese) or "en" (English). Default "ja".
        sort: "relevance" (default), "name" (Japanese syllabary order),
            "projects" (most related projects first), or "products" (most
            related research products first).

    Returns:
        JSON-LD response from CiNii Research as a formatted JSON string.
    """
    sortorder = _sort_order(sort, _RESEARCHER_SORT_ORDERS)
    conditions = {
        "name": name.strip(),
        "affiliation": affiliation.strip(),
        "q": query.strip(),
    }
    conditions = {k: v for k, v in conditions.items() if v}
    if not conditions:
        raise ValueError("give at least one of name, affiliation or query")
    # Researcher search exists only in v2 of the API.
    return await _search("v2/researchers", conditions, sortorder, count, start, lang)


@mcp.tool()
async def get_cinii_item(item_id: str, lang: str = "ja") -> str:
    """Retrieve metadata for a single CiNii Research item by its ID.

    Args:
        item_id: The CiNii Research CRID, e.g. "1971993809790115224". This is
            the numeric part that appears after "https://cir.nii.ac.jp/crid/"
            in the item URL.
        lang: Response language, "ja" (Japanese) or "en" (English). Default "ja".

    Returns:
        JSON-LD metadata for the item as a formatted JSON string.
    """
    url = f"{CINII_ITEM_BASE}{item_id}.json"
    params: dict[str, Any] = {"lang": lang}
    appid = os.environ.get("CINII_APP_ID")
    if appid:
        params["appid"] = appid
    data = await _get_json(url, params)
    return json.dumps(data, ensure_ascii=False, indent=2)


def main() -> None:
    """Entry point for the mcp-cinii server (stdio transport)."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
