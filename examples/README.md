# Examples

Short, working examples for the AI Authority Index™ data. Copy any of them. Each prints the credit to show beside what you make.

| File | What it does |
|---|---|
| [quickstart.py](quickstart.py) | Loads an edition with Python alone and prints its highest CRISP™ scores |
| [live_api.py](live_api.py) | Reads the same edition live, as it stands today. No key needed |
| [quickstart.R](quickstart.R) | Loads an edition in base R and draws a chart |
| [compare_markets.sql](compare_markets.sql) | Puts three markets side by side in DuckDB |

## Use it from an AI assistant

Any assistant that takes a remote MCP server can ask the live Index questions. No sign-in is needed.

```json
{ "mcpServers": { "ai-authority-index": { "url": "https://thirdhemisphere.agency/mcp" } } }
```

Then ask, for example: "Which Australian payments companies do AI engines name most, and how do they speak of them?"

## Read the columns by machine

Each edition updated since 31 December 2026 carries a `datapackage.json` ([Data Package](https://datapackage.org/) version 2) and a `codebook.csv`. Both say what every column means.

## What to watch for

- An empty `crisp_score` means too few answers named the company to score it. It is not a zero.
- Read a topic's percentages beside its `answers` count.
- Don't add topics together, because one answer can count on more than one.
