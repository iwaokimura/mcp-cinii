"""MCP server for CiNii Research API (JSON-LD format)."""

import json
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("mcp-cinii")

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


def _make_params(
    query: str,
    count: int,
    start: int,
    lang: str,
    appid: str | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "q": query,
        "format": "json",
        "count": max(1, min(count, 200)),
        "start": max(1, start),
        "lang": lang,
    }
    if appid:
        params["appid"] = appid
    return params


@mcp.tool()
async def search_cinii(
    query: str,
    count: int = 20,
    start: int = 1,
    lang: str = "ja",
    resource_type: str = "",
) -> str:
    """Search CiNii Research for academic articles, books, grants, and data.

    Args:
        query: Search keywords (e.g. "機械学習" or "machine learning").
        count: Number of results to return (1–200, default 20).
        start: 1-based result offset for pagination (default 1).
        lang: Response language, "ja" (Japanese) or "en" (English). Default "ja".
        resource_type: Filter by resource type.  One of "Article", "Book",
            "Dissertation", "Data", "Research Project", or "" (all types).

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
    params = _make_params(
        query=query,
        count=count,
        start=start,
        lang=lang,
        appid=os.environ.get("CINII_APP_ID"),
    )
    data = await _get_json(f"{CINII_API_BASE}{segment}", params)
    return json.dumps(data, ensure_ascii=False, indent=2)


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
