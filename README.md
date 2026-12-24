# mcp-cinii
MCP for CINII API

An [MCP](https://modelcontextprotocol.io) server that exposes [CiNii Research](https://cir.nii.ac.jp/) search capabilities to LLM clients such as [Claude Code](https://docs.claude.com/en/docs/claude-code/mcp).

## Tools

### `search_cinii`
Search CiNii Research for academic articles, books, grants, and research data.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | string | `""` | Search keywords (e.g. `"機械学習"` or `"machine learning"`) |
| `count` | int | 20 | Number of results (1–200) |
| `start` | int | 1 | 1-based offset for pagination; only the first 10000 results can be retrieved |
| `lang` | string | `"ja"` | Response language: `"ja"` or `"en"` |
| `resource_type` | string | `""` | Filter: `"Article"`, `"Book"`, `"Dissertation"`, `"Data"`, `"Research Project"`, or `""` (all) |
| `title` | string | `""` | Words in the title |
| `creator` | string | `""` | Name of an author or researcher |
| `date_from` / `date_until` | string | `""` | Publication, degree or project date range, as `YYYY` or `YYYYMM` |
| `doi` | string | `""` | DOI (not for `"Book"` or `"Research Project"`) |
| `issn` | string | `""` | ISSN (not for `"Dissertation"` or `"Research Project"`) |
| `has_full_text` | bool | `false` | Only items with a link to the full text (not for `"Research Project"`) |
| `sort` | string | `"relevance"` | `"relevance"`, `"newest"`, `"oldest"`, or `"citations"` (`"Article"` only) |

At least one of `query`, `title`, `creator`, `date_from`, `date_until`, `doi` or `issn` is
required, and all given conditions must match. CiNii silently ignores options that a
resource type does not support, or finds nothing, so this tool rejects them with an error.

Returns CiNii Research JSON-LD response.

### `search_cinii_researchers`
Search CiNii Research for researchers. Give at least one of `name`, `affiliation` or `query`.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `name` | string | `""` | Researcher name (e.g. `"湯川秀樹"`) |
| `affiliation` | string | `""` | Institution name (e.g. `"東京大学"`); results can include people now listed elsewhere |
| `query` | string | `""` | Search keywords, such as a research topic |
| `count` | int | 20 | Number of results (1–200) |
| `start` | int | 1 | 1-based offset for pagination; only the first 10000 results can be retrieved |
| `lang` | string | `"ja"` | Response language: `"ja"` or `"en"` |
| `sort` | string | `"relevance"` | `"relevance"`, `"name"`, `"projects"` (most related projects first) or `"products"` (most related products first) |

Returns CiNii Research JSON-LD response, including identifiers such as NRID and KAKEN
researcher number.

### `get_cinii_item`
Retrieve metadata for a single CiNii Research item by its ID.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `item_id` | string | — | CiNii Research CRID from the item URL (e.g. `"1971993809790115224"`) |
| `lang` | string | `"ja"` | Response language: `"ja"` or `"en"` |

Returns JSON-LD metadata for the item.

> **Known issue (December 2026):** CiNii Research answers item requests with a
> bot-protection challenge instead of data, even with a valid `appid`, so this tool
> currently reports an error. `search_cinii` is not affected.

## Installation

The package is not published on PyPI. Install it from GitHub:

```bash
uv tool install git+https://github.com/iwaokimura/mcp-cinii
```

## Configuration

CiNii Research's OpenSearch API requires an application ID (`appid`). Register as a
developer and obtain one at
[CiNii - API User Registration](https://support.nii.ac.jp/ja/cinii/api/developer),
then set it via the `CINII_APP_ID` environment variable. If unset, requests are sent
without `appid`; searches may still work, but this is outside the documented API usage
and could stop working at any time. An invalid `appid` is rejected with HTTP 403.

## Usage with Claude Code

```bash
claude mcp add --transport stdio cinii -e CINII_APP_ID=<your-appid> -- mcp-cinii
```

## Development

```bash
uv sync --group dev
uv run pytest
```
