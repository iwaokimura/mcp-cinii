"""MCP server for CiNii Research API (JSON-LD format)."""

import json
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("mcp-cinii")

CINII_API_BASE = "https://cir.nii.ac.jp/opensearch/"
CINII_ITEM_BASE = "https://cir.nii.ac.jp/"


def _make_params(
    query: str,
    count: int,
    start: int,
    lang: str,
    resource_type: str | None,
    appid: str | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "q": query,
        "format": "json",
        "count": max(1, min(count, 200)),
        "start": max(1, start),
        "lang": lang,
    }
    if resource_type:
        params["type"] = resource_type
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
    params = _make_params(
        query=query,
        count=count,
        start=start,
        lang=lang,
        resource_type=resource_type or None,
        appid=os.environ.get("CINII_APP_ID"),
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(CINII_API_BASE, params=params)
        response.raise_for_status()
    return json.dumps(response.json(), ensure_ascii=False, indent=2)


@mcp.tool()
async def get_cinii_item(item_id: str, lang: str = "ja") -> str:
    """Retrieve metadata for a single CiNii Research item by its ID.

    Args:
        item_id: The CiNii Research item identifier, e.g. "1390282680310349696".
            This is the numeric part that appears after "https://cir.nii.ac.jp/"
            in the item URL.
        lang: Response language, "ja" (Japanese) or "en" (English). Default "ja".

    Returns:
        JSON-LD metadata for the item as a formatted JSON string.
    """
    url = f"{CINII_ITEM_BASE}{item_id}"
    params: dict[str, Any] = {"format": "json", "lang": lang}
    appid = os.environ.get("CINII_APP_ID")
    if appid:
        params["appid"] = appid
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
    return json.dumps(response.json(), ensure_ascii=False, indent=2)


def main() -> None:
    """Entry point for the mcp-cinii server (stdio transport)."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
