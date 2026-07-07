---
name: baidu-hotsearch
description: Fetch, parse, and print Baidu Top realtime hot search data from https://top.baidu.com/board?tab=realtime as structured JSON. Use when the user asks to scrape Baidu hot searches, Baidu 热搜/热搜榜/实时热点, export Baidu ranking data to JSON, build or debug a Baidu hotsearch crawler, or schedule/automate this specific data collection.
---

# Baidu Hotsearch

## Quick Start

Use the bundled script for normal scraping:

```bash
python3 scripts/fetch_baidu_hotsearch.py
```

The script has no third-party Python dependencies. It fetches the Baidu realtime board, parses the embedded `<!--s-data:{...}-->` payload first, and falls back to lightweight HTML parsing if the structured block is unavailable. By default it prints JSON to stdout, and each emitted item only includes `title` and `description`; use `--full` to emit all normalized item fields.

## Workflow

1. Prefer `scripts/fetch_baidu_hotsearch.py` instead of rewriting crawler code.
2. Run without an output parameter for normal use; the script prints JSON directly to stdout.
3. Write output to a user-facing path only when the user explicitly asks for a deliverable or saved file.
4. Validate the result by loading or inspecting the JSON and checking `count` plus the first few `items`.
5. If Baidu changes the page, inspect the current HTML for `s-data`, `hotList`, `cards`, `hotScore`, and `word` before patching selectors.

## Output Shape

Return a JSON object with:

- `source`: fixed value `baidu_top_realtime`
- `source_url`: scraped URL
- `fetched_at`: UTC ISO timestamp
- `count`: number of items emitted
- `items`: hot search entries

By default, each item includes `title` and `description`.

With `--full`, each item includes `rank`, `title`, `query`, `hot_score`, `hot_score_text`, `hot_change`, `hot_tag`, `description`, `url`, `app_url`, `image`, `is_top`, and `source_index`.

## Script Options

```bash
python3 scripts/fetch_baidu_hotsearch.py \
  --url "https://top.baidu.com/board?tab=realtime" \
  --limit 50 \
  --timeout 10 \
  --full
```

Use `--compact` when the consumer needs single-line JSON.
Use `-o/--output` only when a saved JSON file is explicitly needed.

## Notes

- Baidu may return 51 entries because the pinned/top entry is separate from normal rank numbering.
- Preserve Chinese text by writing JSON with UTF-8 and `ensure_ascii=False`.
- Use browser-like request headers; empty or bot-like headers are more likely to get unstable responses.
