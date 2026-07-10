# mcp-cinii
MCP for CINII API

An [MCP](https://modelcontextprotocol.io) server that exposes [CiNii Research](https://cir.nii.ac.jp/) search capabilities to LLM clients such as [Claude Code](https://docs.claude.com/en/docs/claude-code/mcp).

## Tools

### `search_cinii`
Search CiNii Research for academic articles, books, grants, and research data.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | string | — | Search keywords (e.g. `"機械学習"` or `"machine learning"`) |
| `count` | int | 20 | Number of results (1–200) |
| `start` | int | 1 | 1-based offset for pagination |
| `lang` | string | `"ja"` | Response language: `"ja"` or `"en"` |
| `resource_type` | string | `""` | Filter: `"Article"`, `"Book"`, `"Dissertation"`, `"Data"`, `"Research Project"`, or `""` (all) |

Returns CiNii Research JSON-LD response.

### `get_cinii_item`
Retrieve metadata for a single CiNii Research item by its ID.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `item_id` | string | — | Numeric ID from the item URL (e.g. `"1390282680310349696"`) |
| `lang` | string | `"ja"` | Response language: `"ja"` or `"en"` |

Returns JSON-LD metadata for the item.

## Installation

```bash
pip install mcp-cinii
```

## Usage with Claude Code

```bash
claude mcp add --transport stdio cinii -- mcp-cinii
```

## Development

```bash
pip install -e ".[dev]"
pytest
```
